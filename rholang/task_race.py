"""Two independent MM2 comparisons against one task tool. Offline only."""
from . import task_decision, task_restore, task_tool
from .task_decision import initial, lookup


def install(run, keys):
    source = task_tool.install(run, keys, race=True)
    return task_decision.add_decisions(task_restore.add_refresh(source, run), run)


def govern(state, actor, signal, deploy, *, run):
    facts, store, job = state
    ignored = "Ignored", state, ["Quiet"], []

    def project(selected):
        return task_restore.transition([facts, store, selected], actor, signal, deploy, run=run)

    match actor, signal, job:
        case "helper", ["Answer", _, ["Define", _, _, other]], ["Compared", ticket, _, _, draft, _]:
            if not store[2] or store[3] or other == draft or facts[3][1][1] != ["Did", "propose", job]:
                return ignored
            kind, (after, _, testing), effect, details = project(["Lesson", ticket])
            if kind != "Proposed":
                return ignored
            return kind, [after, store, ["Pair", store[1], job, testing]], effect, details
        case _, _, ["Pair", base, first, second]:
            match actor, signal:
                case ("runner", ["Check", _]) | ("helper", ["Answer", _, ["Rests"]]):
                    selected, other = second, first
                case "owner", ["Decide", ticket, _, _]:
                    selected, other = (first, second) if ticket == first[1] else (second, first)
                case _:
                    return project(job)
            if base != store[1]:
                return ignored
            kind, (after, chosen, waiting), effect, details = project(selected)
            if kind == "Ignored":
                return ignored
            if kind == "Revise":
                waiting = first
            elif kind == "Compared":
                waiting = ["Pair", base, first, waiting]
            elif kind == "Pause":
                waiting = job
            elif kind == "Kept":
                waiting = other
            return kind, [after, chosen, waiting], effect, details
        case _:
            return project(job)


def transition(state, actor, signal, deploy, *, run):
    return task_decision.transition(state, actor, signal, deploy, run=run, govern=govern)


if __name__ == "__main__":
    from .evidence import KEYS
    print(install("0" * 32, KEYS), end="")
