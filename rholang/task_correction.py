"""Resume a buffered correction through the same lesson as an ordinary Event."""
from . import task_buffer, task_tool
from .task_tool import initial


def install(run, keys):
    return task_tool.install(run, keys, correction=True)


def transition(state, actor, signal, deploy, *, run):
    facts, store, job = state
    if actor == "agent" and job[:1] == ["Held"] and signal == ["Buffer", job[3], "include-waiting"]:
        if store[2] and not store[3]:
            saved = [job[3], deploy, "include-waiting"]
            return "Buffered", [facts, store, ["Buffered", saved, job]], ["Quiet"], saved
    if (actor == "agent" and job[:1] == ["Buffered"] and job[1][2] == "include-waiting"
            and not job[2] and signal == ["Resume", job[1]]
            and facts[1] == ["Turn", ["Rest"]] and facts[4] == ["Ready"]):
        event = ["Event", facts[2][1], store[1], "include-waiting"]
        return task_tool.transition(state, actor, event, deploy)
    return task_buffer.transition(state, actor, signal, deploy, run=run)


if __name__ == "__main__":
    from .evidence import KEYS
    print(install("0" * 32, KEYS), end="")
