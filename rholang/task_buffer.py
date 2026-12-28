"""Save one later task question through a held send and the original Pause."""
from . import gslt, task_confirm, task_tool
from .task_tool import initial


def install(run, keys):
    return task_tool.install(run, keys, buffering=True)


def transition(state, actor, signal, deploy, *, run):
    facts, store, job = state
    if signal == ["Inspect"]:
        return task_tool.transition(state, actor, signal, deploy)
    if (job[:1] == ["Held"] and actor == "agent" and len(signal) == 3
            and signal[:2] == ["Buffer", job[3]] and signal[2] in ("query.1", "query.2")):
        saved = [job[3], deploy, signal[2]]
        return "Buffered", [facts, store, ["Buffered", saved, job]], ["Quiet"], saved
    if job[:1] != ["Buffered"]:
        return task_confirm.transition(state, actor, signal, deploy, run=run)

    _, saved, pending = job
    if not pending and facts[1] == ["Turn", ["Rest"]] and facts[4] == ["Ready"]:
        if actor != "agent" or signal != ["Resume", saved]:
            return "Ignored", state, ["Quiet"], []
        kind, after, effect, details = gslt.reduce(actor, facts, ["Event", saved[2]])
        return kind, [after, store, []], effect, details

    # Only the original job can contribute to this turn's model context.
    kind, (after, chosen, waiting), effect, details = task_confirm.transition(
        [facts, store, pending], actor, signal, deploy, run=run)
    return kind, [after, chosen, ["Buffered", saved, waiting]], effect, details


if __name__ == "__main__":
    from .evidence import KEYS
    print(install("0" * 32, KEYS), end="")
