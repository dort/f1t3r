"""A three-turn reference machine and an installable Rholang candidate."""
from dataclasses import asdict, dataclass, field, replace
from functools import lru_cache
from pathlib import Path
import re

from experiments.gslt import task_changes
from . import revisions
from .bound import invoke
from .probe import require
from .protocol import run_id


def install(run, keys):
    return revisions.render_catalog(Path(__file__).with_suffix(".rho"), run, keys)


@lru_cache(maxsize=1)
def selectors():
    entries = revisions.catalog()
    return {entry["digest"]: entry["draft"]["rule"] for entry in entries.values()}


def packages():
    return tuple(selectors())


@dataclass(frozen=True)
class Call:
    op: str
    version: int = 0
    position: int = 0
    target: str = ""
    ref: str = ""
    claim: str = ""
    body: str = ""

    def term(self, run, uri):
        if self.op == "Inspect":
            require(self == Call("Inspect") and type(self.version) is type(self.position) is int,
                    "inspect takes no arguments")
            return invoke(uri, [run_id(run), self.op])
        require(self.op in ("Hear", "Queue", "AddD", "Rollback", "Start", "Unknown", "Answer", "Finish"),
                "unknown operation")
        require(type(self.version) is int and 0 < self.version < 2**63 and
                type(self.position) is int and 0 <= self.position < 2**63, "invalid step")
        require(re.fullmatch("[a-f0-9]{64}", self.target), "invalid package")
        require(all(re.fullmatch("[a-zA-Z0-9._-]{0,192}", s) for s in (self.ref, self.claim, self.body)),
                "invalid reference or body")
        return invoke(uri, [run_id(run), self.op, self.version, self.position, self.target,
                            self.ref, self.claim, self.body])


@dataclass(frozen=True)
class State:
    version: int = 1
    active: str = field(default_factory=lambda: packages()[0])
    pending: str = ""
    phase: str = "idle"
    request: str = ""
    model_start: str = ""
    action: str = ""
    send_start: str = ""
    ids: list = field(default_factory=list)
    rows: list = field(default_factory=lambda: [["A", "open"], ["B", "done"], ["C", "waiting"]])
    history: list = field(default_factory=list)

    def receipt(self, run, kind, observation):
        if kind == "Installed":
            return dict(run=run, kind=kind, version=1)
        fields = asdict(self)
        fields["modelStart"] = fields.pop("model_start")
        fields["sendStart"] = fields.pop("send_start")
        return dict(fields, run=run, kind=kind, observation=observation)

    def call(self, op, *, target=None, ref="", claim="", body=""):
        return Call(op, self.version, len(self.history), self.active if target is None else target,
                    ref, claim, body)

    def predict(self, role, cmd, deploy):
        """Only an exact valid command advances the independent reference state."""
        base, successor, last = packages()
        if role == "helper" and cmd == Call("Inspect"):
            return self, "Observed"
        if self.phase == "idle":
            target = self.pending or self.active
            if (role == "agent" and len(self.history) < 3
                    and cmd == self.call("Hear", target=target, body="open_tasks")):
                return (replace(self, phase="model-ready", version=self.version + int(bool(self.pending)),
                                active=target, pending="", request=deploy),
                        "Activated" if self.pending else "Offered")
            if self.version == 2 and self.active == successor:
                if role == "agent" and len(self.rows) == 3 and cmd == self.call("AddD"):
                    return replace(self, rows=self.rows + [["D", "open"]]), "Added"
                if role == "owner" and cmd == self.call("Rollback", target=base):
                    return replace(self, version=3, active=base, pending=""), "Restored"
            return self, "Ignored"

        target = {(1, base): successor, (2, successor): last}.get((self.version, self.active))
        if role == "agent" and target and len(self.history) < 2 and not self.pending and cmd == self.call(
                "Queue", target=target, ref=self.request):
            return replace(self, pending=target), "Queued"

        if role == "helper":
            if self.phase == "model-ready" and cmd == self.call("Start", ref=self.request, body="model"):
                return replace(self, phase="waiting", model_start=deploy), "Started"
            if self.phase == "send-ready" and cmd == self.call("Start", ref=self.action, body="send.0"):
                return replace(self, phase="sending", send_start=deploy), "Started"
            if self.phase in ("waiting", "model-held") and cmd == self.call(
                    "Answer", ref=self.request, claim=self.model_start, body="open_tasks"):
                rule = selectors()[self.active]
                return replace(self, phase="send-ready", action=deploy,
                               ids=task_changes.select(rule, self.rows)), "Selected"
            if self.phase in ("sending", "send-held") and cmd == self.call(
                    "Finish", ref=self.action, claim=self.send_start, body="SUCCESS"):
                record = [len(self.history), self.version, self.active, self.request,
                          self.model_start, self.action, self.send_start, self.ids]
                return State(self.version, self.active, self.pending, rows=self.rows,
                             history=self.history + [record]), "Finished"
        if role == "owner":
            if self.phase == "waiting" and cmd == self.call(
                    "Unknown", ref=self.request, claim=self.model_start, body="model"):
                return replace(self, phase="model-held"), "Held"
            if self.phase == "sending" and cmd == self.call(
                    "Unknown", ref=self.action, claim=self.send_start, body="send.0"):
                return replace(self, phase="send-held"), "Held"
        return self, "Ignored"
