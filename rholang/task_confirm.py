"""Record a single owner confirmation after a held open_tasks claim. Offline only."""
from . import task_send, task_tool
from .task_tool import initial


def install(run, keys):
    return task_tool.install(run, keys, confirmation=True)


def transition(state, actor, signal, deploy, *, run):
    facts, store, job = state
    if actor == "owner" and job[:1] == ["Held"]:
        _, offer, winner, hold = job
        accepted = ["Accepted", run, offer, winner]
        if signal == ["Confirm", hold, [accepted]]:
            statement = ["OwnerConfirmed", accepted, hold, deploy]
            history = ["Add", ["Did", "send.0", statement], facts[3][1]]
            after = [*facts[:3], ["Past", history], facts[4]]
            return "Recorded", [after, store, []], ["Quiet"], [winner, hold, deploy]
    return task_send.transition(state, actor, signal, deploy)


if __name__ == "__main__":
    from .evidence import KEYS
    print(install("0" * 32, KEYS), end="")
