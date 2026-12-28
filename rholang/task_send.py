"""One open_tasks answer offered to a synthetic destination. No dispatch."""
from . import gslt, task_tool
from .task_tool import initial


def install(run, keys):
    return task_tool.install(run, keys, delivery=True)


def transition(state, actor, signal, deploy):
    facts, store, job = state
    quiet = ["Quiet"]
    ignored = "Ignored", state, quiet, []
    if signal == ["Inspect"]:
        return task_tool.transition(state, actor, signal, deploy)
    if job[:1] == ["Request"]:
        if actor != "agent" or signal != ["Step"]:
            return ignored
        question = ["Question", job[1], deploy]
        return task_tool.transition([facts, store, question], actor, signal, deploy)
    if job[:1] == ["Question"]:
        if actor != "helper" or signal != ["Answer", facts[4][1], ["Wants", "open_tasks"]]:
            return ignored
        kind, (after, _, _), effect, details = task_tool.transition([facts, store, []], actor, signal, deploy)
        if kind != "Note" or effect != quiet:
            return ignored
        # Read the actual Did from Past. In Augment it can differ from the prediction.
        offer = ["send.0", "fixture", job[1], job[2], facts[4][1], store[1], deploy, after[3][1][1][2]]
        return kind, [after, store, ["Offered", offer]], quiet, details
    if job[:1] == ["Offered"]:
        if actor == "helper" and signal == ["Start", job[1]]:
            return "Started", [facts, store, ["Started", job[1], deploy]], quiet, [deploy]
        return ignored
    if job[:1] == ["Started"]:
        if actor == "owner" and signal == ["Unknown", job[1], job[2]]:
            return "Held", [facts, store, ["Held", job[1], job[2], deploy]], quiet, [job[2], deploy]
        return ignored
    if job[:1] == ["Held"]:
        return ignored
    if (actor == "agent" and signal == ["Event", facts[2][1], store[1], "query-send"]
            and facts[1] == ["Turn", ["Rest"]] and store[2] and not job):
        _, after, _, _ = gslt.reduce(actor, facts, ["Event", "query-send"])
        return "Hear", [after, store, ["Request", deploy]], quiet, []
    return task_tool.transition(state, actor, signal, deploy)


if __name__ == "__main__":
    from .evidence import KEYS
    print(install("0" * 32, KEYS), end="")
