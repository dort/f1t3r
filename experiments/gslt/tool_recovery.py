"""One synthetic shell position within a pinned step. No shell or channel is invoked.

A trusted harness supplies the accepted call, verified role and evidence.
Each mutation models one serialized controller transition.
"""
from hashlib import sha256

from .task_changes import encode

NOTICE = "I’m waiting for confirmation of an earlier tool call."


def offer(state, step, revision, *, request, model_call, depends, route,
          position, tool_revision, arguments):
    """Record the accepted call before any worker can claim it."""
    bound = state["step"]
    if not bound or type(revision) is not int or (step, revision) != (bound["id"], bound["revision"]):
        raise ValueError("wrong step")
    if (any(type(index) is not int or index < 0 for index in (model_call, position))
            or not all(isinstance(s, str) and s for s in (request, depends, route, tool_revision))):
        raise ValueError("incomplete call binding")
    binding = dict(step=step, revision=revision, package=bound["digest"], request=request,
                   model_call=model_call, depends=depends, route=route, position=position,
                   tool="shell", tool_revision=tool_revision, arguments=sha256(encode(arguments)).hexdigest())
    action = sha256(encode(binding)).hexdigest()
    if "tool" in bound:
        if bound["tool"]["action"] != action:
            raise ValueError("conflicting call")
    else:
        bound["tool"] = dict(action=action, binding=binding, status="offered")
    return action


def start(state, action, start_id, tool_revision):
    """Only a new transition to started allows a single external invocation."""
    tool = (state["step"] or {}).get("tool")
    if (not tool or tool["status"] != "offered" or action != tool["action"]
            or tool_revision != tool["binding"]["tool_revision"]
            or not isinstance(start_id, str) or not start_id):
        return False
    tool.update(status="started", start=start_id)
    return True


def notice(state):
    """A read-only decision. The route and notice ID survive loss of the worker."""
    tool = (state["step"] or {}).get("tool")
    if tool and tool["status"] == "started":
        return dict(id=tool["action"], route=tool["binding"]["route"], text=NOTICE)
    return None


def resolve(state, action, start_id, role, outcome):
    """Accept the original verified result or the owner's statement that the call ran."""
    tool = (state["step"] or {}).get("tool")
    if (not tool or tool["status"] != "started" or action != tool["action"]
            or start_id != tool["start"]):
        return False
    if role == "owner" and outcome == "ran":
        tool.update(status="finished", evidence="owner-ran", result=None)
    elif role == "helper" and isinstance(outcome, str) and outcome:
        tool.update(status="finished", evidence="observed", result=outcome)
    else:
        return False
    return True
