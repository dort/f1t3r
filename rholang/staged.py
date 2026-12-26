"""Candidate staged protocol. One fixed challenge with one signer and one send.

The outer driver validates the settled grant before Start. Only the unique
winning Start allows dispatch. A later observer must reconcile, never resend.
"""
from dataclasses import dataclass, replace
from pathlib import Path
import json
import re

from .protocol import TOKEN, run_id

SOURCE = Path(__file__).with_name("staged.rho")
REFERENCE = re.compile(r"[A-Za-z0-9._:-]{1,256}")


@dataclass(frozen=True)
class Command:
    op: str
    slot: str
    body: str = ""
    ref: str = ""
    event: str = "input.1"
    route: str = "chat.1"
    depends: str = "input.1"
    version: int = 1
    attempt: int = 1

    def envelope(self):
        for value in (self.event, self.route, self.op, self.slot):
            if not isinstance(value, str) or not TOKEN.fullmatch(value):
                raise ValueError("invalid identifier")
        for value in (self.body, self.depends, self.ref):
            if not isinstance(value, str) or (value and not REFERENCE.fullmatch(value)):
                raise ValueError("invalid evidence")
        for number in (self.version, self.attempt):
            if type(number) is not int or not 0 < number < 2**63:
                raise ValueError("invalid version or attempt")
        return [self.event, self.route, self.depends, self.version, self.attempt,
                self.op, self.slot, self.body, self.ref]


def term(run, command):
    run_id(run)
    if command is None:
        return SOURCE.read_text(encoding="utf-8").replace("RUN_ID", run)
    return (
        'new signer(`rho:system:deployerId`), reply(`rho:system:deployId`) in {\n'
        f'  @["f1t3r.stage.{run}", *signer]!({json.dumps(command.envelope())}, *reply)\n'
        '}'
    )


@dataclass(frozen=True)
class Progress:
    phase: str = "idle"
    prompt: str = ""
    answer: str = ""
    request: str = ""
    action: str = ""

    def receipt(self, run, kind):
        if kind == "Installed":
            return dict(run=run, kind=kind, version=1)
        return dict(run=run, kind=kind, version=1, event="input.1", route="chat.1",
                    depends="input.1", attempt=1, phase=self.phase, prompt=self.prompt,
                    answer=self.answer, request=self.request, action=self.action)

    def step(self, run, cmd):
        """Independent prediction for one settled command. No permission on inspection."""
        if cmd.envelope()[:5] != ["input.1", "chat.1", "input.1", 1, 1]:
            return self, "Ignored"
        op = (cmd.op, cmd.slot, cmd.body)
        if self.phase == "idle" and op == ("Hear", "input", "ping." + run):
            return replace(self, phase="received", prompt=cmd.body), "Received"
        if self.phase == "received" and op == ("Ask", "model", ""):
            return replace(self, phase="model-ready"), "Ask"
        if self.phase == "model-ready" and op == ("Start", "model", "") and cmd.ref:
            return replace(self, phase="waiting", request=cmd.ref), "Started"
        if self.phase == "waiting" and cmd.ref == self.request and op == ("Unknown", "model", ""):
            return replace(self, phase="model-held"), "Held"
        if self.phase in ("waiting", "model-held") and cmd.ref == self.request:
            if op == ("Send", "send.0", "pong." + run):
                return replace(self, phase="send-ready", answer=cmd.body), "Run"
        if self.phase == "send-ready" and op == ("Start", "send.0", "") and cmd.ref:
            return replace(self, phase="sending", action=cmd.ref), "Started"
        if self.phase == "sending" and cmd.ref == self.action and op == ("Unknown", "send.0", ""):
            return replace(self, phase="send-held"), "Held"
        if self.phase in ("sending", "send-held") and cmd.ref == self.action:
            if op == ("Result", "send.0", "SUCCESS"):
                return replace(self, phase="done"), "Noted"
        return self, "Ignored"
