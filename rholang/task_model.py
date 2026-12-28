"""Scripted proposal answers. Each invocation receives one model offer and no earlier files."""
import json
import sys


def propose(offer):
    tag, number, (context, (_, base, current, _, _), (job, parent), history) = offer
    if (tag, context, job) != ("AskModel", "Context", "Lesson"):
        raise ValueError("expected a proposal question")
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
    source = "\n".join(f"(exec {i} (, (Status $task {s})) (, (Include $task Yes)))"
                       for i, s in enumerate(statuses))
    return ["Answer", number, ["Define", base, parent, ["open_tasks", "NoArgs", "Ids", source]]]


if __name__ == "__main__":
    print(json.dumps(propose(**json.load(sys.stdin))))
