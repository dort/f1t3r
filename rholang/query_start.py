"""F5. Bind one model Start to a recovered query on the repaired task tool."""
from pathlib import Path
from textwrap import dedent, indent

from . import last_batch, pending_query, task_decision, task_package
from .probe import require
from .task_package import initial


def install(run, keys):
    source = task_package.install(run, keys)
    layer = Path(__file__).with_suffix(".rho").read_text()
    # Reuse the complete adoption and question checks from PendingQuery.
    body = Path(pending_query.__file__).with_suffix(".rho").read_text()
    require(layer.count("PENDING_QUERY") == 1, "unexpected query reader")
    layer = layer.replace("PENDING_QUERY", indent(dedent(body), " " * 8).strip())
    reader = last_batch.reader_route(run, "QueryAttempt", '["QueryAttempt"]',
                                    "@facts, @store, @job, @decisions <<- cell",
                                    "queryAttempt!(facts, store, job, decisions, *result)")
    route = f'            ["{run}", ["Decision", ticket]] =>'
    for old, new in (
        ("lessonStep, govern,", "lessonStep, packageStep, queryAttempt, govern,"),
        ("contract govern(", "contract packageStep("),
        ("  contract entry(", layer + "\n  contract entry("),
        (route, reader + route),
    ):
        require(source.count(old) == 1, "unexpected publication controller")
        source = source.replace(old, new)
    return source


def read(state):
    facts, store, job, decisions = state
    start = []
    if job[:1] == ["ModelStarted"]:
        _, job, start = job
    record = pending_query.read([facts, store, job, decisions])
    return [start, *record] if len(record) == 2 else record


def govern(state, actor, signal, deploy, *, run):
    facts, store, job = state
    ignored = "Ignored", state, ["Quiet"], []
    if job[:1] == ["Request"] and store[3]:
        kind, after, effect, details = task_package.govern(state, actor, signal, deploy, run=run)
        if kind == "Ask" and effect[0] == "AskModel":
            return kind, after, ["Quiet"], details
        return ignored
    if job[:1] == ["Question"] and store[3]:
        if facts[4][:1] != ["Model"]:
            return ignored
        refs = [facts[4][1], *job[1:], store[1]]
        if actor == "helper" and signal == ["StartModel", *refs]:
            return "ModelStarted", [facts, store, ["ModelStarted", job, deploy]], ["Quiet"], [deploy, *refs]
        return ignored
    if job[:1] == ["ModelStarted"]:
        if facts[4][:1] != ["Model"]:
            return ignored
        _, question, winner = job
        n = facts[4][1]
        tool = ["Wants", "open_tasks"]
        if actor == "helper" and signal == ["AnswerModel", n, *question[1:], store[1], winner, tool]:
            kind, after, effect, details = task_package.govern(
                [facts, store, question], actor, ["Answer", n, tool], deploy, run=run)
            if kind == "Note" and effect == ["Quiet"] and after[2][:1] == ["Offered"]:
                return kind, after, effect, [*details, winner]
        return ignored
    return task_package.govern(state, actor, signal, deploy, run=run)


def transition(state, actor, signal, deploy, *, run):
    if signal in (["Inspect"], ["Refresh"]):
        return task_package.transition(state, actor, signal, deploy, run=run)
    if signal != ["QueryAttempt"]:
        return task_decision.transition(state, actor, signal, deploy, run=run, govern=govern)
    if actor != "runner":
        return "Ignored", state, ["Quiet"], []
    return "QueryAttempt", state, ["Quiet"], [deploy, read(state)]


if __name__ == "__main__":
    print(install("0" * 32, task_package.KEYS), end="")
