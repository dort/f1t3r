"""F5. Look up the last repaired MM2 query by Step after losing Note."""
from pathlib import Path

from . import last_batch, query_start, task_package
from .probe import require


def initial():
    # Four fields on cell, one private archive entry.
    return [*task_package.initial(), []]


def install(run, keys):
    source = query_start.install(run, keys)
    contract = Path(__file__).with_suffix(".rho").read_text()
    # The result is historical. Do not combine it with a later live view.
    reader = last_batch.reader_route(run, "QueryResult", '["QueryResult", step]', "@saved <<- archive",
                                     """match saved {
                        [ref, value] => {
                          if (ref == step) { result!(value) } else { result!([]) }
                        }
                        _ => result!([])
                      }""")
    route = f'            ["{run}", ["QueryAttempt"]] =>'
    for old, new in (
        ("queryAttempt, govern,", "queryAttempt, archive, saveQuery, govern,"),
        ("  cell!([", "  archive!([]) |\n  cell!(["),
        ("  contract entry(", contract + "  contract entry("),
        (route, reader + route),
        ("} else { updated!(decisions) } |", """} else {
                      match [kind, job] {
                        ["Note", ["ModelStarted", ["Question", _, _], _]] =>
                          saveQuery!(facts, store, job, decisions, waiting, details, *actual.toString(), *updated)
                        _ => updated!(decisions)
                      }
                    } |"""),
    ):
        require(source.count(old) == 1, "unexpected model Start installation")
        source = source.replace(old, new)
    return source


def completion(live, waiting, details, deploy):
    _, (_, event, step), start = live[2]
    match query_start.read(live), waiting, details:
        case ([winner, base, ["AwaitAnswer", n, context]],
              ["Offered", offer], [writer, value, prediction, ref]):
            expected = ["send.0", "fixture", event, step, n, live[1][1], deploy, value]
            if start == winner == ref and writer == live[1][1] and offer == expected:
                return ["Complete", start, base, context, offer, prediction]
    return ["Incomplete"]


def transition(state, actor, signal, deploy, *, run):
    *live, saved = state
    if len(signal) == 2 and signal[0] == "QueryResult":
        if actor != "runner":
            return "Ignored", state, ["Quiet"], []
        result = saved[1] if saved and saved[0] == signal[1] else []
        return "QueryResult", state, ["Quiet"], [deploy, result]

    kind, after, effect, details = query_start.transition(live, actor, signal, deploy, run=run)
    if kind == "Note" and live[2][:1] == ["ModelStarted"]:
        saved = [live[2][1][2], completion(live, after[2], details, deploy)]
    return kind, [*after, saved], effect, details


if __name__ == "__main__":
    print(install("0" * 32, task_package.KEYS), end="")
