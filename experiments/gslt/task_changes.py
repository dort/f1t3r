"""Offline specification for the open_tasks example in the port plan.

A JSON snapshot stands for one settled controller record. No service or
worker is contacted. The script supplies model tool calls, never active code.
"""
from copy import deepcopy
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
from tempfile import TemporaryDirectory

STATUSES = ("open", "done", "waiting")
WORKERS = ("one", "two", "three")


def encode(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def initial():
    return {"revision": 0, "active": None, "changes": {}, "step": None,
            "rows": [["A", "open"], ["B", "done"]], "results": {}, "rollbacks": {}}


def snapshot(state):
    """Switch workers after losing all Python object identity and local variables."""
    return json.loads(encode(state))


def select(rule, rows):
    return [identifier for identifier, status in rows if status in rule["include"]]


def examine(rule, request):
    """The protected reference cases come from the request, not the candidate."""
    if (type(rule) is not dict or set(rule) != {"name", "include"} or
            rule["name"] != "open_tasks" or type(rule["include"]) is not list or
            not 1 <= len(rule["include"]) <= 3 or
            any(x not in STATUSES for x in rule["include"]) or
            len(set(rule["include"])) != len(rule["include"])):
        return {"error": "unsupported tool description"}
    checked = changed = 0
    for size in range(5):
        for statuses in product(STATUSES, repeat=size):
            rows = [[str(i), s] for i, s in enumerate(statuses)]
            old = [i for i, s in rows if s == "open"]
            expected = old if request == "create" else [i for i, s in rows if s != "done"]
            value = select(rule, rows)
            checked += 1
            if value != expected:
                return {"checked": checked, "rows": rows, "expected": expected,
                        "got": value, "error": "counterexample"}
            changed += int(old != value)
    return {"checked": checked, "changed_from_open": changed}


def propose(state, change, base, request, arguments, parent=None):
    """Record a draft from one model call. The harness supplies identity and request."""
    if not isinstance(change, str) or not change or type(base) is not int or request not in ("create", "include-waiting"):
        raise ValueError("unknown base or request")
    rule = json.loads(arguments)
    draft = {"base": base, "request": request, "rule": rule, "parent": parent}
    if change in state["changes"]:
        old = state["changes"][change]
        if encode(old["draft"]) != encode(draft):
            raise ValueError("change ID reused for another proposal")
        return old["status"]
    if base != state["revision"] or (state["active"] is None) != (request == "create"):
        raise ValueError("request does not apply at this revision")
    if parent is not None:
        previous = state["changes"][parent]
        if (previous["status"] != "rejected" or previous["draft"]["base"] != base
                or previous["draft"]["request"] != request):
            raise ValueError("repair needs a rejected draft on this request")
    state["changes"][change] = {"draft": draft, "status": "proposed", "fallback": state["active"]}
    return "proposed"


def package(state, change):
    entry = state["changes"][change]
    fallback = entry["fallback"]
    return encode({"id": change, "draft": entry["draft"],
                   "fallback": state["changes"][fallback]["digest"] if fallback else None})


def test_draft(state, change):
    entry = state["changes"][change]
    if entry["status"] == "proposed":
        draft = entry["draft"]
        evidence = examine(draft["rule"], draft["request"])
        entry["digest"] = sha256(package(state, change)).hexdigest()
        entry["evidence"] = evidence
        entry["status"] = "rejected" if "error" in evidence else "tested"
    return deepcopy(entry["evidence"])


def required(state, change):
    """The selected package and its immediately usable rollback target."""
    for key in (change, state["changes"][change]["fallback"]):
        if key is None:
            continue
        payload = package(state, key)
        digest = state["changes"][key]["digest"]
        if sha256(payload).hexdigest() != digest:
            raise ValueError("tested package changed")
        yield digest, payload


def copies(state, change, root):
    files = list(required(state, change))
    replicas = []
    for worker in WORKERS:
        try:
            if all((root / worker / digest).read_bytes() == data for digest, data in files):
                replicas.append(worker)
        except FileNotFoundError:
            pass
    return replicas


def publish(state, change, root, worker):
    """Independent directories stand in for copies, never for independent hosts."""
    if worker not in WORKERS:
        raise ValueError("unknown worker")
    entry = state["changes"][change]
    if entry["status"] not in ("tested", "activated"):
        raise ValueError("only tested packages may be published")
    directory = root / worker
    directory.mkdir(exist_ok=True)
    for digest, data in required(state, change):
        temporary = directory / (digest + ".partial")
        temporary.write_bytes(data)
        temporary.replace(directory / digest)


def activate(state, change, root):
    entry = state["changes"][change]
    if entry["status"] in ("rejected", "stale", "activated"):
        return entry["status"]
    if entry["status"] != "tested":
        return "needs-test"
    if entry["draft"]["base"] != state["revision"]:
        entry["status"] = "stale"
        return "stale"
    if state["step"] is not None:
        return "busy"
    replicas = copies(state, change, root)
    if len(replicas) < 2:
        return "incomplete"
    state["revision"] += 1
    state["active"] = change
    entry.update(status="activated", at=state["revision"], replicas=replicas)
    return "activated"


def begin(state, step):
    if state["step"] is not None or step in state["results"] or state["active"] is None:
        raise ValueError("step unavailable")
    state["step"] = {"id": step, "revision": state["revision"],
                     "change": state["active"], "rows": deepcopy(state["rows"])}


def finish(state, step, revision, root, worker):
    """The worker needs the exact installed bytes. Refuse stale cached rules."""
    bound = state["step"]
    if type(revision) is not int or not bound or (step, revision) != (bound["id"], bound["revision"]):
        raise ValueError("no matching outstanding step")
    if worker not in WORKERS:
        raise ValueError("unknown worker")
    change = bound["change"]
    digest = state["changes"][change]["digest"]
    payload = (root / worker / digest).read_bytes()
    if sha256(payload).hexdigest() != digest:
        raise ValueError("invalid replica")
    result = select(json.loads(payload)["draft"]["rule"], bound["rows"])
    state["results"][step] = {"revision": revision, "value": result}
    state["step"] = None
    return list(result)


def rollback(state, decision, base, root):
    """Separate operator transition. Restore the previous manifest over current rows."""
    if type(base) is not int:
        raise ValueError("invalid rollback base")
    if decision in state["rollbacks"]:
        previous = state["rollbacks"][decision]
        if previous["base"] != base:
            raise ValueError("conflicting rollback ID")
        return previous["at"]
    if state["step"] or state["revision"] != base or state["active"] is None:
        raise ValueError("unsafe rollback boundary")
    target = state["changes"][state["active"]]["fallback"]
    if target is None:
        raise ValueError("no earlier tool")
    if len(copies(state, target, root)) < 2:
        raise ValueError("rollback target unavailable")
    state["active"] = target
    state["revision"] += 1
    state["rollbacks"][decision] = {"at": state["revision"], "base": base, "target": target}
    return state["revision"]


def draft(*statuses):
    return json.dumps({"name": "open_tasks", "include": list(statuses)})


def demonstration(root):
    """First worker disappears after the first activation. Drive the remaining calls."""
    state = initial()
    propose(state, "c1", 0, "create", draft("open"))
    test_draft(state, "c1")
    for worker in WORKERS:
        publish(state, "c1", root, worker)
    activate(state, "c1", root)
    # Remove only this synthetic worker's copy. Continue from serialized data.
    (root / "one" / state["changes"]["c1"]["digest"]).unlink()
    state = snapshot(state)
    state["rows"].append(["C", "waiting"])
    begin(state, "before")
    finish(state, "before", 1, root, "two")
    propose(state, "bad", 1, "include-waiting", draft(*STATUSES))
    witness = test_draft(state, "bad")
    if witness.get("rows") != [["0", "done"]]:
        raise AssertionError(witness)
    state = snapshot(state)
    propose(state, "c2", 1, "include-waiting", draft("open", "waiting"), parent="bad")
    test_draft(state, "c2")
    for worker in ("two", "three"):
        publish(state, "c2", root, worker)
    activate(state, "c2", root)
    begin(state, "after")
    finish(state, "after", 2, root, "three")
    state["rows"].append(["D", "open"])
    state = snapshot(state)
    # A returning worker has only the old package. Replaying either
    # activation returns its original decision without applying it again.
    publish(state, "c1", root, "one")
    for change in ("c1", "c2"):
        activate(state, change, root)
    rollback(state, "restore", 2, root)
    begin(state, "restored")
    finish(state, "restored", 3, root, "two")
    for change in ("c1", "c2"):
        activate(state, change, root)
    propose(state, "c3", 3, "include-waiting", draft("waiting", "open"))
    return state


if __name__ == "__main__":
    with TemporaryDirectory() as directory:
        result = demonstration(Path(directory))
    print(json.dumps({"revision": result["revision"], "results": result["results"],
                      "rejection": result["changes"]["bad"]["evidence"],
                      "repair": result["changes"]["c2"]["evidence"]}, indent=2))
