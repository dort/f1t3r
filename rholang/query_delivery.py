"""F5. Replay the local MM2 answer before granting a send Start on a separate copy."""
from pathlib import Path

from . import query_confirmation, query_start, task_package
from .probe import require
from .query_confirmation import initial


def install(run, keys):
    source = query_confirmation.install(run, keys)
    contract = Path(__file__).with_suffix(".rho").read_text()
    decision = '                    ["owner", ["Decide", ticket, _, _]] =>'
    guard = """                    ["helper", ["Start", _]] =>
                      startDelivery!(signal, *actual.toString(), facts, store, job, decisions, *result)
"""
    for old, new in (
        ("findConfirmation, govern,", "findConfirmation, startDelivery, replayDelivery, govern,"),
        ("  contract entry(", contract + "  contract entry("),
        (decision, guard + decision),
    ):
        require(source.count(old) == 1, "unexpected confirmation controller")
        source = source.replace(old, new)
    return source


def replay_matches(state, run):
    facts, store, job, decisions, saved = state
    match job, saved:
        case (["Offered", ["send.0", "fixture", event, step, n, writer, note, value] as offer],
              [ref, ["Complete", model, base, ["Context", _, _, past] as context, recorded, prediction]]):
            if ref != step or recorded != offer or writer != store[1]:
                return False
        case _:
            return False
    before = ["State", ["NoTurn"], facts[2], ["Past", past], ["Model", n]]
    claim = ["ModelStarted", ["Question", event, step], model]
    attempt = query_start.read([before, store, claim, decisions])
    if attempt != [model, base, ["AwaitAnswer", n, context]]:
        return False
    answer = ["AnswerModel", n, event, step, writer, model, ["Wants", "open_tasks"]]
    replay = query_start.govern([before, store, claim], "helper", answer, note, run=run)
    return replay == ("Note", [facts, store, job], ["Quiet"], [writer, value, prediction, model])


def transition(state, actor, signal, deploy, *, run):
    if actor == "helper" and len(signal) == 2 and signal[0] == "Start":
        _, store, job, *_ = state
        match store[2:4]:
            case [[_, _, _, "Extend", _], []]:
                pass
            case _:
                if job != ["Offered", signal[1]] or not replay_matches(state, run):
                    return "Ignored", state, ["Quiet"], []
    return query_confirmation.transition(state, actor, signal, deploy, run=run)


if __name__ == "__main__":
    print(install("0" * 32, task_package.KEYS), end="")
