"""Scripted proposal answers. Each invocation receives one model offer and no earlier files."""
import json
import sys


def propose(offer):
    tag, number, (context, (_, base, current, _, _), job, history) = offer
    if (tag, context) != ("AskModel", "Context"):
        raise ValueError("expected a proposal question")
    if job[:1] == ["Compared"] and current and history[1] == ["Did", "propose", job]:
        return define(number, base, job[1], ["waiting", "open"])
    if len(job) != 2 or job[0] != "Lesson":
        raise ValueError("expected a lesson")
    parent = job[1]
    if not current and not parent:
        statuses = ["open"]
    elif current and not parent:
        statuses = ["open", "done", "waiting"]
    else:
        tag, tool, (kind, rejected, _, _, _, witness) = history[1]
        if ((tag, tool, kind, rejected) != ("Did", "propose", "Revise", parent)
                or witness != ["Witness", "done", "No", "Yes"]):
            raise ValueError("missing the completed-task counterexample")
        statuses = ["open", "waiting"]
    return define(number, base, parent, statuses)


def define(number, base, parent, statuses):
    source = "\n".join(f"(exec {i} (, (Status $task {s})) (, (Include $task Yes)))"
                       for i, s in enumerate(statuses))
    return ["Answer", number, ["Define", base, parent, ["open_tasks", "NoArgs", "Ids", source]]]


if __name__ == "__main__":
    print(json.dumps(propose(**json.load(sys.stdin))))
