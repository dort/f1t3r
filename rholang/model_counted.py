"""Specialize the allowance fixture's unary number. Retain the frozen wire recipes."""
import json
import sys

from . import (bound, check_replies, gslt, model_allowance_worker, model_clients,
               model_encoding_worker, model_refusal_worker)
from .model_allowance import Allowance
from .probe import require
from .protocol import run_id

# Limit expansion by this offline reader. The closed 215-refusal schedule
# fits. A larger number needs a different reader or a new request recipe.
MAX_EXPANSION = 256


def install(run, keys, *, preferred, limit):
    source = Allowance(limit).install(run, keys, preferred=preferred)
    return specialize(source)


def specialize(source):
    """Use the same GSLT number in both allowance experiments."""
    # Only Ask constructs a successor. The outstanding read also destructures
    # it to compare against Model. All other consumers compare entire terms.
    ask = gslt.compile_rule(next(rule for rule in gslt.RULES if rule["name"] == "Ask"))
    counted = (ask.replace('["At", vn]', '["At", ["Number", vn]]')
               .replace('["Next", vn]', '["Number", (vn + 1)]')
               .replace('["Model", vn]', '["Model", ["Number", vn]]')
               .replace('["AskModel", vn, vh]', '["AskModel", ["Number", vn], vh]'))
    for old, new in (
        ('["At", ["Zero"]]', '["At", ["Number", 0]]'),
        (ask, counted),
        ('["At", ["Next", nextNumber]]', '["At", ["Number", nextNumber]]'),
        ('if (n == nextNumber and owner == writer', 'if (nextNumber == (n.nth(1) + 1) and owner == writer'),
    ):
        require(source.count(old) == 1, f"unexpected allowance copy near {old}")
        source = source.replace(old, new)
    require('"Next"' not in source and '"Zero"' not in source, "unconverted question number")
    check_replies.check(source)
    return source


def convert(term, *, expand=False):
    """Bijection on the closed fixture vocabulary. Never apply to arbitrary JSON."""
    if isinstance(term, dict):
        return {k: convert(v, expand=expand) for k, v in term.items()}
    if not isinstance(term, list):
        return term
    if term[:1] == ["Number"]:
        require(expand and len(term) == 2 and type(term[1]) is int and 0 <= term[1] <= MAX_EXPANSION,
                "unsupported flat number")
        value = ["Zero"]
        for _ in range(term[1]):
            value = ["Next", value]
        return value
    if term[:1] in (["Next"], ["Zero"]):
        require(not expand, "unexpected unary number")
        n = 0
        while term != ["Zero"]:
            require(isinstance(term, list) and len(term) == 2 and term[0] == "Next", "invalid unary number")
            n, term = n + 1, term[1]
        return ["Number", n]
    return [convert(item, expand=expand) for item in term]


def command_term(run, uri, signal):
    if signal[:1] == ["PastPage"]:
        match signal:
            case ["PastPage", ["Checkpoint", position, total, str(writer)]]:
                require(type(position) is int and type(total) is int and 0 < position <= total < 2**63,
                        "invalid Past position")
                gslt.Call([writer]).term(run, uri)
                return bound.invoke(uri, [run_id(run), signal])
        raise ValueError("invalid Past cursor")
    if len(signal) == 2 and signal[0] == "ReleaseHistory" and signal[1] in ("Released", "Ask", "NoReply", "Noted"):
        return gslt.Call(signal).term(run, uri)
    if len(signal) == 4 and signal[:2] == ["ReleaseHistory", "Continue"]:
        minimum, cursor = signal[2:]
        require(cursor != [], "pin the continuation")
        model_allowance_worker.history_term(run, uri, cursor, kind="ReleaseHistory")
        require(type(minimum) is int and 2 < cursor[0] < minimum < 2**63, "invalid continuation position")
        return bound.invoke(uri, [run_id(run), signal])
    if len(signal) == 3 and signal[0] == "ReleaseHistory":
        targets = signal[2:] if signal[1] in ("Before", "Held") else signal[1:]
        for target in targets:
            require(target != [], "pin the historical position")
            model_allowance_worker.history_term(run, uri, target, kind="ReleaseHistory")
        return bound.invoke(uri, [run_id(run), signal])
    if len(signal) == 3 and signal[0] == "BufferedTurn":
        require(isinstance(signal[2], str), "expected a Buffer writer")
        gslt.Call([signal[2]]).term(run, uri)
        model_allowance_worker.history_term(run, uri, signal[1], kind=signal[0])
        return bound.invoke(uri, [run_id(run), signal])
    if len(signal) == 2 and signal[0] in ("ModelHistory", "ReleaseHistory", "DeliveryStatus", "BufferedTurn", "PastPair"):
        return model_allowance_worker.history_term(run, uri, signal[1], kind=signal[0])
    gslt.Call(convert(signal, expand=True)).term(run, uri)
    return bound.invoke(uri, [run_id(run), signal])


def original(payload):
    return dict(payload, receipt=convert(payload["receipt"], expand=True))


def live_start(before):
    session = model_encoding_worker.live_start(original(before))
    command = convert(next(session))
    # The verified win includes At(n+1). A worker that can only read n
    # must stop before reserving a unit and blocking a more capable peer.
    require(command[1][1] < MAX_EXPANSION, "cannot check the winning counter")
    own, won, after = yield command
    yield session.send((own, convert(won, expand=True), original(after)))


def report(**payload):
    return convert(model_refusal_worker.report(**original(payload)))


def answer(**payload):
    return convert(model_encoding_worker.answer(**original(payload)))


def recover(**payload):
    read = model_allowance_worker.history if "target" in payload else model_allowance_worker.current
    # Both history and current return flat keys. The only suggested command,
    # ResumeModel, names writers and has no question number.
    return read(**original(payload))


if __name__ == "__main__":
    if sys.argv[1:] == ["--render"]:
        print(install("0" * 32, model_clients.KEYS, preferred="clientA", limit=216), end="")
    else:
        print(json.dumps(recover(**json.load(sys.stdin))))
