"""Scripted proposal answers. Each invocation receives one model offer and no earlier files."""
import json
import sys


def propose(offer, *, batch=False, flat=False):
    tag, number, (context, (_, base, current, _, _), job, history) = offer
    if (tag, context) != ("AskModel", "Context"):
        raise ValueError("expected a proposal question")
    if flat:
        if (type(number) is not int or not 0 <= number < 2**63 or not isinstance(history, list)
                or not history or not isinstance(history[0], list)):
            raise ValueError("expected an integer and a flat task history")
        latest = history[0]
    else:
        latest = history[1] if history != ["Nil"] else []
    if job[:1] == ["Compared"] and current and latest == ["Did", "propose", job]:
        return define(number, base, job[1], ["waiting", "open"])
    if len(job) != 2 or job[0] != "Lesson":
        raise ValueError("expected a lesson")
    parent = job[1]
    if not current and not parent:
        statuses = ["open"]
    elif current and not parent:
        statuses = ["open", "done", "waiting"]
    else:
        if batch and latest[:2] == ["Did", "open_tasks"]:
            if flat and len(history) < 2:
                raise ValueError("missing the completed-task counterexample")
            latest = history[1] if flat else history[2][1]  # The verdict preceded the local use.
        tag, tool, (kind, rejected, _, _, _, witness) = latest
        if ((tag, tool, kind, rejected) != ("Did", "propose", "Revise", parent)
                or witness != ["Witness", "done", "No", "Yes"]):
            raise ValueError("missing the completed-task counterexample")
        statuses = ["open", "waiting"]
    proposal = define(number, base, parent, statuses)
    if batch:
        if not current:
            raise ValueError("no offered open_tasks tool")
        proposal[2] = ["Batch", proposal[2], ["Wants", "open_tasks"]]
    return proposal


def define(number, base, parent, statuses):
    source = "\n".join(f"(exec {i} (, (Status $task {s})) (, (Include $task Yes)))"
                       for i, s in enumerate(statuses))
    return ["Answer", number, ["Define", base, parent, ["open_tasks", "NoArgs", "Ids", source]]]


if __name__ == "__main__":
    print(json.dumps(propose(**json.load(sys.stdin))))
