"""Closed, synthetic input language and an independent oracle for the probe.

No model SDK, shard library or network is needed for this module. A run is
exactly one conversation, one attempt, one send, and one version.
"""
from dataclasses import dataclass, replace
from pathlib import Path
import re

SOURCE = Path(__file__).with_name("controller.rho")
RUN = re.compile(r"[0-9a-f]{32}")
TOKEN = re.compile(r"[a-zA-Z0-9._:-]{1,128}")


def run_id(run):
    if not isinstance(run, str) or not RUN.fullmatch(run):
        raise ValueError("expected a 32-character lowercase hex run ID")
    return run


def install(run):
    return SOURCE.read_text(encoding="utf-8").replace("RUN_ID", run_id(run))


@dataclass(frozen=True)
class Event:
    op: str
    body: str = ""
    event: str = "input.1"
    route: str = "chat.1"
    version: int = 1
    attempt: int = 1
    slot: str = "model"

    def __post_init__(self):
        for text in (self.event, self.route, self.slot):
            if not isinstance(text, str) or not TOKEN.fullmatch(text):
                raise ValueError("unsafe or empty identifier")
        if self.op not in ("Hear", "Answer", "Unknown", "Result", "Inspect"):
            raise ValueError("unknown operation")
        if not isinstance(self.body, str) or (self.body != "" and not TOKEN.fullmatch(self.body)):
            raise ValueError("unsafe message")
        if self.op in ("Hear", "Answer") and not self.body:
            raise ValueError("expected a message")
        for number in (self.version, self.attempt):
            if type(number) is not int or not 0 < number < 2**63:
                raise ValueError("expected a positive signed 64-bit integer")

    def term(self, run):
        return (
            'new signer(`rho:system:deployerId`), reply(`rho:system:deployId`) in {\n'
            f'  @"f1t3r.demo.{run_id(run)}"!(*signer, "{self.op}", "{self.event}", '
            f'"{self.route}", {self.version}, {self.attempt}, "{self.slot}", "{self.body}", *reply)\n'
            '}'
        )


@dataclass(frozen=True)
class State:
    phase: str = "idle"
    event: str = ""
    route: str = ""
    prompt: str = ""
    answer: str = ""

    def advance(self, command):
        """The expected state and *new* permission, independently of the .rho file."""
        if command.version != 1 or command.attempt != 1:
            return self, "Ignored"
        if self.phase == "idle":
            if command.op == "Hear" and command.slot == "model":
                return State("waiting", command.event, command.route, command.body), "Ask"
            return self, "Ignored"

        if (command.event, command.route) != (self.event, self.route):
            return self, "Ignored"
        if self.phase in ("waiting", "held") and command.slot == "model":
            if command.op == "Answer":
                return replace(self, phase="sending", answer=command.body), "Run"
            if command.op == "Unknown" and self.phase == "waiting" and not command.body:
                return replace(self, phase="held"), "Held"
        if (self.phase, command.op, command.slot, command.body) == (
            "sending", "Result", "send.0", "SUCCESS"
        ):
            return replace(self, phase="done"), "Noted"
        return self, "Ignored"

    def receipt(self, run, kind):
        if kind == "Denied":
            return {"run": run, "kind": kind}
        if kind == "Installed":
            return {"run": run, "kind": kind, "version": 1}
        return {"run": run, "kind": kind, "version": 1, "attempt": 1,
                "phase": self.phase, "event": self.event, "route": self.route,
                "prompt": self.prompt, "answer": self.answer}


def _same_term(actual, expected):
    # True == 1 in Python, including inside a nested task revision or model offer.
    if type(actual) is not type(expected):
        return False
    if isinstance(expected, dict):
        return actual.keys() == expected.keys() and all(_same_term(actual[k], v) for k, v in expected.items())
    if isinstance(expected, list):
        return len(actual) == len(expected) and all(map(_same_term, actual, expected))
    return actual == expected


def check_receipt(actual, expected):
    if type(actual) is not dict or not _same_term(actual, expected):
        raise ValueError(f"unexpected deploy receipt: expected {expected!r}, got {actual!r}")
