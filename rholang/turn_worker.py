"""Disposable helper for the closed three-turn probe. No access to a signing key."""
import base64
import json
import os

from experiments.gslt.task_changes import encode
from . import helpers
from .effects import Held
from .probe import require
from .protocol import run_id
from .turns import Call

# A fixed response for the only available tool. Arguments are closed and empty.
ANSWER = {"choices": [{"message": {"role": "assistant", "tool_calls": [
    {"id": "selector.0", "type": "function", "function": {"name": "open_tasks", "arguments": "{}"}}
]}}]}


def binding(view):
    """All routing and call coordinates are fixed by the installed fixture and position."""
    pos = len(view["history"])
    return dict(run=run_id(view["run"]), position=pos, version=view["version"], package=view["active"],
                event=f"input.{pos}", route=f"chat.{pos}", depends=f"input.{pos}", call=0, attempt=1,
                request=view["request"], modelStart=view["modelStart"])


def payload(view):
    return dict(model="fake", messages=[{"role": "user", "content": "List open tasks."}],
                tools=[{"type": "function", "function": {"name": "open_tasks",
                        "parameters": {"type": "object", "properties": {}, "additionalProperties": False}}}],
                metadata=binding(view))


def delivery(view):
    return dict(binding(view), action=view["action"], sendStart=view["sendStart"],
                slot="send.0", text=json.dumps(view["ids"]))


def log_path(root, view, slot):
    return root / f"{len(view['history'])}-{'provider' if slot == 'model' else 'inbox'}.jsonl"


def check_proof(root, view, slot):
    """The fixture's independent logs survive the loss of the helper directory."""
    try:
        row, = helpers.read(log_path(root, view, slot))
        if slot == "model":
            require(row["path"] == "/chat/completions" and row["has_authorization"] is False
                    and row["status"] == 200 and row["attempt"] == "1" and row["session"] == view["run"]
                    and row["request_deploy_id"] == view["request"], "wrong provider receipt")
            for name, expected in (("body", payload(view)), ("response_body", ANSWER)):
                require(base64.b64decode(row[name], validate=True) == json.dumps(expected).encode(),
                        "different provider " + name)
        else:
            require(encode(row) == encode(delivery(view)), "wrong delivery")
    except (OSError, LookupError, ValueError, TypeError) as exc:
        raise Held(f"missing or inconsistent {slot} evidence") from exc


def propose(view, root):
    """One trusted observation can authorize a proposal, never an external call."""
    require(view["kind"] == "Observed", "need a new controller observation")
    phase = view["phase"]
    if phase == "idle":
        return None
    version, position, target = view["version"], len(view["history"]), view["active"]
    if phase in ("model-ready", "send-ready"):
        slot, ref = ("model", view["request"]) if phase == "model-ready" else ("send.0", view["action"])
        if log_path(root, view, slot).exists():
            raise Held("unclaimed offer already has external evidence")
        return Call("Start", version, position, target, ref, "", slot)
    if phase in ("waiting", "model-held"):
        check_proof(root, view, "model")
        return Call("Answer", version, position, target, view["request"], view["modelStart"], "open_tasks")
    if phase in ("sending", "send-held"):
        check_proof(root, view, "send.0")
        return Call("Finish", version, position, target, view["action"], view["sendStart"], "SUCCESS")
    raise Held("unknown phase")


def confirm(before, started, observed):
    """Only the direct reply to this worker's Start plus a later matching read permits dispatch."""
    require(before["kind"] == "Observed" and before["phase"] in ("model-ready", "send-ready"),
            "expected unclaimed offer")
    require(started["kind"] == "Started" and observed["kind"] == "Observed",
            "no winning Start or no confirmation")
    require(len({row["observation"] for row in (before, started, observed)}) == 3, "reused observation")
    name, phase = ("modelStart", "waiting") if before["phase"] == "model-ready" else ("sendStart", "sending")
    # A queue change between reads is harmless. The running package and action cannot change.
    for row in (started, observed):
        expected = dict(before, phase=phase, kind=row["kind"], observation=row["observation"],
                        pending=row["pending"], **{name: started["observation"]})
        require(encode(row) == encode(expected), "Start did not survive or binding changed")


def worker(channel, view, receipts, checkout, cut):
    """One process, at most one live Start. The parent verifies and submits every command."""
    try:
        cmd = propose(view, receipts)
    except Held as exc:
        channel.send(("held", str(exc)))
        return
    channel.send(("proposal", cmd))
    if not cmd or cmd.op != "Start":
        return
    if cut == "before-start":
        os._exit(21)
    started, observed = channel.recv()
    confirm(view, started, observed)
    if cut == "before-effect":
        os._exit(22)
    log = log_path(receipts, observed, cmd.body)
    if log.exists():
        raise Held("effect already recorded")
    if cmd.body == "model":
        handler = helpers.provider_handler(checkout)
        answer = helpers.exchange(handler, log, observed["run"], 1, observed["request"], payload(observed), ANSWER)
        require(answer == ANSWER, "unexpected selection")
    else:
        helpers.append(log, delivery(observed))
    if cut == "after-effect":
        os._exit(23)
    check_proof(receipts, observed, cmd.body)
