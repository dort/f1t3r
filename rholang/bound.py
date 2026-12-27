"""Bounded three-signer protocol. The caller cannot select its role in a command."""
from dataclasses import dataclass, replace
import inspect
import json
from pathlib import Path
import re

from . import helpers
from .deploy import digest
from .protocol import run_id
from .staged import Command

SOURCE = Path(__file__).with_suffix(".rho")
TOOL = digest(inspect.getsource(helpers.send))
ROLES = ("owner", "agent", "helper")
LOCAL_KEYS = {role: ("04" + str(i) * 128) for i, role in enumerate(ROLES, 1)}
URI = re.compile(r"rho:id:[a-z0-9]{54}")


def unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate argument key")
    return obj


def normalized(run, raw, revision=TOOL):
    """Accept only the closed, string-valued send schema. Keep raw bytes for audit."""
    run_id(run)
    if revision != TOOL or type(raw) is not str:
        raise ValueError("unavailable revision or malformed tool call")
    args = json.loads(raw, object_pairs_hook=unique)
    if args != {"channel": "fixture", "content": "pong." + run}:
        raise ValueError("unexpected send arguments")
    intent = dict(run=run, step="step.1", call=0, attempt=1, slot="send.0", route="chat.1",
                  tool="send", revision=revision, arguments=args)
    canonical = json.dumps(intent, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return dict(raw=raw, canonical=canonical, digest=digest(canonical), revision=revision)


def expected(run):
    raw = helpers.completion(run)["choices"][0]["message"]["tool_calls"][0]["function"]["arguments"]
    return normalized(run, raw)


def bind_signers(text, run, keys, *, runner=False):
    roles = ROLES + ("runner",) if runner else ROLES
    if (set(keys) != set(roles) or len(set(keys.values())) != len(roles)
            or not all(re.fullmatch(r"04[a-f0-9]{128}", key) for key in keys.values())):
        raise ValueError(f"expected {len(roles)} distinct test public keys")
    text = text.replace("RUN_ID", run_id(run))
    for role in roles:
        text = text.replace(role.upper() + "_PK", keys[role])
    return text


def install(run, keys):
    text = bind_signers(SOURCE.read_text(), run, keys)
    return text.replace("TOOL_REV", TOOL).replace("INTENT_ID", expected(run)["digest"])


def invoke(uri, fields):
    if not URI.fullmatch(uri):
        raise ValueError("invalid registry URI")
    return (
        'new lookup(`rho:registry:lookup`), target, reply(`rho:system:deployId`) in {\n'
        f'  lookup!(`{uri}`, *target) |\n'
        f'  for (entry <- target) {{ entry!({json.dumps(fields)}, *reply) }}\n'
        '}'
    )


@dataclass(frozen=True)
class Call(Command):
    step: str = "step.1"
    call: int = 0
    tool: str = TOOL

    def fields(self, run):
        event, route, depends, version, attempt, *rest = self.envelope()
        if (not re.fullmatch(r"[a-z0-9.]{1,64}", self.step) or type(self.call) is not int
                or not 0 <= self.call < 2**63 or not re.fullmatch(r"[a-f0-9]{64}", self.tool)):
            raise ValueError("invalid call binding")
        return [run_id(run), event, route, self.step, self.call, depends, version, attempt, self.tool, *rest]

    def term(self, run, uri):
        return invoke(uri, self.fields(run))


@dataclass(frozen=True)
class State:
    phase: str = "idle"
    request: str = ""
    action: str = ""

    def receipt(self, run, kind):
        if kind == "Installed":
            return dict(run=run, kind=kind, version=1)
        return dict(run=run, kind=kind, phase=self.phase, request=self.request, action=self.action,
                    event="input.1", route="chat.1", depends="input.1", step="step.1", call=0,
                    attempt=1, version=1, tool=TOOL)

    def predict(self, run, role, cmd, deploy):
        """Independent rules for a single call. Role is derived by the observer."""
        if cmd.fields(run)[:9] != [run, "input.1", "chat.1", "step.1", 0, "input.1", 1, 1, TOOL]:
            return self, "Ignored"
        event = (role, cmd.op, cmd.slot, cmd.body, cmd.ref)
        if self.phase == "idle" and event == ("agent", "Hear", "input", "ping." + run, ""):
            return replace(self, phase="received"), "Received"
        if self.phase == "received" and event == ("agent", "Ask", "model", "", ""):
            return replace(self, phase="model-ready", request=deploy), "Ask"
        if self.phase == "model-ready" and event == ("helper", "Start", "model", "", self.request):
            return replace(self, phase="waiting"), "Started"
        if self.phase == "waiting" and event == ("owner", "Unknown", "model", "", self.request):
            return replace(self, phase="model-held"), "Held"
        if self.phase in ("model-held", "waiting") and event == (
                "helper", "Send", "send.0", expected(run)["digest"], self.request):
            return replace(self, phase="send-ready", action=deploy), "Run"
        if self.phase == "send-ready" and event == ("helper", "Start", "send.0", "", self.action):
            return replace(self, phase="sending"), "Started"
        if self.phase == "sending" and event == ("owner", "Unknown", "send.0", "", self.action):
            return replace(self, phase="send-held"), "Held"
        if self.phase in ("send-held", "sending") and event == (
                "helper", "Result", "send.0", "SUCCESS", self.action):
            return replace(self, phase="done"), "Noted"
        return self, "Ignored"


# Local reader of the concrete decision rows. It cannot evaluate the registry,
# deploy metadata, language syntax, locking or block finality.
IGNORE = 'change!("Ignored", phase, request, action)'
ARM = re.compile(r'\s*(\[[^\]]+\]) =>\s+if \(ref == (request|action|"")\) '
                 r'\{ change!\((.+?)\) \}\s+else \{ ' + re.escape(IGNORE) + r' \}')


class Table:
    def __init__(self, run, keys):
        self.run = run
        source = install(run, keys)
        outer = source.split("match envelope {", 1)[1].split(", op, slot, body, ref]", 1)[0]
        self.prefix = json.loads(outer + "]")
        body = source.split("match [pk.bytesToHex(), phase, op, slot, body] {", 1)[1]
        body, rest = body.split("_ => ", 1)
        if rest.count(IGNORE) != 2:
            raise ValueError("bad fallback")
        self.rules = {}
        while body.strip():
            match = ARM.match(body)
            if not match:
                raise ValueError("unknown rule syntax")
            key, ref, fields = match.groups()
            pattern = tuple(json.loads(key))
            if pattern in self.rules:
                raise ValueError("duplicate rule")
            self.rules[pattern] = (ref, fields.split(", "))
            body = body[match.end():]

    def apply(self, state, signer, cmd, deploy):
        rule = self.rules.get((signer, state.phase, cmd.op, cmd.slot, cmd.body))
        env = {"request": state.request, "action": state.action, "*actual.toString()": deploy}
        def value(name):
            return json.loads(name) if name.startswith('"') else env[name]
        if cmd.fields(self.run)[:9] != self.prefix or rule is None or cmd.ref != value(rule[0]):
            return state, "Ignored"
        kind, *fields = map(value, rule[1])
        return State(*fields), kind
