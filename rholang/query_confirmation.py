"""F5. Recover a confirmed send and the original repaired query from one peek."""
from pathlib import Path

from . import last_batch, query_result, task_package
from .probe import require
from .query_result import initial


def install(run, keys):
    source = query_result.install(run, keys)
    contract = Path(__file__).with_suffix(".rho").read_text().replace("RUN_ID", run)
    reader = last_batch.reader_route(
        run, "QueryConfirmation", '["QueryConfirmation", step]',
        "@facts, _, _, _ <<- cell & @saved <<- archive",
        """match saved {
                        [ref, ["Complete", _, _, _, _, _]] => {
                          if (ref == step) {
                            findConfirmation!(facts.nth(3).nth(1), saved.nth(1), *result)
                          } else { result!([]) }
                        }
                        _ => result!([])
                      }""")
    route = f'            ["{run}", ["QueryResult", step]] =>'
    for old, new in (
        ("archive, saveQuery, govern,", "archive, saveQuery, findConfirmation, govern,"),
        ("  contract entry(", contract + "  contract entry("),
        (route, reader + route),
    ):
        require(source.count(old) == 1, "unexpected query result installation")
        source = source.replace(old, new)
    return source


def read(state, run, step):
    facts, _, _, _, saved = state
    match saved:
        case [ref, ["Complete", _, _, context, offer, _] as record] if ref == step:
            noted = ["Add", ["Did", "open_tasks", offer[7]], context[3]]
        case _:
            return []
    past = facts[3][1]
    while past[:1] == ["Add"]:
        _, entry, past = past
        match entry:
            case ["Did", "send.0", ["OwnerConfirmed", ["Accepted", source, sent, start], hold, writer]]:
                if source == run and sent == offer:
                    return [record, start, hold, writer] if past == noted else []
            case ["Did", "open_tasks", _] if past == context[3]:
                break
    return []


def transition(state, actor, signal, deploy, *, run):
    if len(signal) == 2 and signal[0] == "QueryConfirmation":
        if actor != "runner":
            return "Ignored", state, ["Quiet"], []
        return "QueryConfirmation", state, ["Quiet"], [deploy, read(state, run, signal[1])]
    return query_result.transition(state, actor, signal, deploy, run=run)


if __name__ == "__main__":
    print(install("0" * 32, task_package.KEYS), end="")
