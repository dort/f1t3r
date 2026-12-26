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


def start(state, action, start_id, tool_revision, *, statement=None, retired_start=None):
    """The trusted harness supplies a verified retirement of the previous worker, if needed."""
    tool = (state["step"] or {}).get("tool")
    if (not tool or action != tool["action"]
            or tool_revision != tool["binding"]["tool_revision"]
            or not isinstance(start_id, str) or not start_id):
        return False
    if tool["status"] == "retry-pending":
        if (statement != tool["statement"] or retired_start != tool["start"]
                or start_id == tool["start"] or any(r["start"] == start_id for r in tool.get("prior", []))):
            return False
        tool.setdefault("prior", []).append(dict(start=retired_start, statement=tool.pop("statement"),
                                                  outcome="did-not-run"))
    elif tool["status"] != "offered" or statement is not None or retired_start is not None:
        return False
    tool.update(status="started", start=start_id)
    return True


def notice(state):
    """A read-only decision. The route and notice ID survive loss of the worker."""
    tool = (state["step"] or {}).get("tool")
    if tool and tool["status"] in ("started", "retry-pending", "disputed"):
        identity = tool["action"]
        if tool.get("prior") or tool["status"] != "started":
            identity = sha256(encode([identity, tool["start"], tool["status"]])).hexdigest()
        text = {"started": NOTICE, "retry-pending": "I’m waiting for the earlier worker to stop.",
                "disputed": "I have conflicting reports about an earlier tool call."}
        return dict(id=identity, route=tool["binding"]["route"], text=text[tool["status"]])
    return None


def resolve(state, action, start_id, role, outcome, *, statement=None):
    """Accept verified evidence. A non-execution statement alone never grants dispatch."""
    tool = (state["step"] or {}).get("tool")
    if (not tool or tool["status"] not in ("started", "retry-pending")
            or action != tool["action"] or start_id != tool["start"]):
        return False
    if role == "owner" and outcome == "did-not-run":
        if (tool["status"] != "started" or not isinstance(statement, str) or not statement
                or any(r["statement"] == statement for r in tool.get("prior", []))):
            return False
        tool.update(status="retry-pending", statement=statement)
    elif tool["status"] == "retry-pending":
        if not (role == "helper" and isinstance(outcome, str) and outcome):
            return False
        tool.update(status="disputed", conflicting_result=outcome)
    elif role == "owner" and outcome == "ran":
        tool.update(status="finished", evidence="owner-ran", result=None)
    elif role == "helper" and isinstance(outcome, str) and outcome:
        tool.update(status="finished", evidence="observed", result=outcome)
    else:
        return False
    return True
