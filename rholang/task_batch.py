"""Propose a task tool edit and use the offered version in the same answer. Offline only."""
from . import gslt, task_decision, task_restore, task_tool
from .task_decision import initial, lookup


def install(run, keys):
    source = task_tool.install(run, keys, batch=True)
    return task_decision.add_decisions(task_restore.add_refresh(source, run), run)


def govern(state, actor, signal, deploy, *, run):
    facts, store, job = state
    _, base, current, fallback, rows = store
    ignored = "Ignored", state, ["Quiet"], []
    if signal in (["Inspect"], ["Refresh"]):
        return task_restore.transition(state, actor, signal, deploy, run=run)
    match actor, signal, job, facts[4]:
        case ("helper", ["Answer", n, ["Batch", ["Define", _, _, _] as change, ["Wants", "open_tasks"]]],
              ["Lesson", _], ["Model", _]):
            if not current or fallback:
                return ignored
            kind, (after, _, testing), effect, details = task_tool.transition(
                state, actor, ["Answer", n, change], deploy)
            if kind != "Proposed":
                return ignored
            return kind, [after, store, ["Batch", base, testing]], effect, details
        case "runner", ["Check", ticket], ["Batch", writer, testing], ["Tool", n, "propose"]:
            if writer != base:
                return ignored
            kind, (after, _, waiting), effect, details = task_tool.transition(
                [facts, store, testing], actor, signal, deploy)
            if kind not in ("Compared", "Revise"):
                return ignored
            pending = ["State", ["NoTurn"], after[2], after[3], ["Tool", n, "open_tasks"]]
            return kind, [pending, store, ["NextCall", base, ticket, deploy, waiting]], effect, details
        case ("runner", ["Continue", writer, ref, check], ["NextCall", saved, ticket, tested, waiting],
              ["Tool", n, "open_tasks"]):
            if not (writer == saved == base and ref == ticket and check == tested):
                return ignored
            ids = task_tool.select(current[4][3], rows)
            kind, after, effect, _ = gslt.reduce("helper", facts, ["Result", n, "open_tasks", ids])
            if kind != "Note" or effect != ["Quiet"]:
                return ignored
            return kind, [after, store, waiting], effect, [base, ids, []]
        case _, _, ["Batch" | "NextCall", *_], _:
            return ignored
        case _:
            return task_restore.transition(state, actor, signal, deploy, run=run)


def transition(state, actor, signal, deploy, *, run):
    return task_decision.transition(state, actor, signal, deploy, run=run, govern=govern)


if __name__ == "__main__":
    from .evidence import KEYS
    print(install("0" * 32, KEYS), end="")
