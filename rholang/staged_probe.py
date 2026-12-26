"""Run the staged synthetic conversation locally or on the isolated test shard."""
import argparse
from dataclasses import asdict
import json
import os
from pathlib import Path
import re
import uuid

from . import helpers
from .deploy import digest
from .effects import Held, Journal
from .probe import Trace, require
from .staged import Command, Progress, term
from .transport import ROOT, TestShard


# Limited reader for the literal rows of staged.rho. It assumes the enclosing
# envelope check, unique cell, private name and receipt shape. No eval().
ARM = re.compile(
    r'\s*(\[[^\]]+\])\s*=>\s*'
    r'(?:if \(ref (==|!=) (request|action|"")\) \{ )?'
    r'change!\(([^()]+)\)'
)
IGNORED = 'change!("Ignored", phase, prompt, text, request, action)'


def rows(run):
    body = term(run, None).split("match [phase, op, slot, body] {", 1)[1]
    body, fallback = body.split("_ => ", 1)
    require(fallback.startswith(IGNORED), "unexpected default arm")
    table = {}
    while body.strip():
        match = ARM.match(body)
        require(match is not None, "unexpected match syntax")
        pattern, operator, operand, fields = match.groups()
        key = tuple(json.loads(pattern))
        require(key not in table, "duplicate arm")
        output = fields.split(", ")
        require(len(key) == 4 and len(output) == 6, "invalid arm")
        table[key] = (operator, operand, output)
        body = body[match.end():].lstrip()
        if operator:
            tail = re.match(r'\}\s*else \{ ' + re.escape(IGNORED) + r' \}', body)
            require(tail is not None, "unexpected refusal")
            body = body[tail.end():]
    return table


def evaluate(table, state, cmd):
    if cmd.envelope()[:5] != ["input.1", "chat.1", "input.1", 1, 1]:
        return state, "Ignored"
    row = table.get((state.phase, cmd.op, cmd.slot, cmd.body))
    if row is None:
        return state, "Ignored"
    bindings = dict(phase=state.phase, prompt=state.prompt, text=state.answer,
                    request=state.request, action=state.action, body=cmd.body, ref=cmd.ref)

    def value(field):
        return json.loads(field) if field.startswith('"') else bindings[field]

    operator, operand, fields = row
    if operator and ((cmd.ref == value(operand)) != (operator == "==")):
        return state, "Ignored"
    kind, *args = map(value, fields)
    return Progress(*args), kind


class StagedTrace(Trace):
    def __init__(self, run, mode):
        super().__init__(run, mode)
        self.state = Progress()

    def check_start(self, cmd):
        if cmd and cmd.op == "Start":
            kind = {"model": "Ask", "send.0": "Run"}[cmd.slot]
            require(cmd.ref and cmd.ref == self.actions.get(kind), "wrong grant at dispatch")

    def accept(self, record, cmd):
        self.check_start(cmd)
        require(record["command"] == (asdict(cmd) if cmd else None), "wrong command")
        after, kind = (self.state, "Installed") if cmd is None else self.state.step(self.run, cmd)
        return self.accept_observation(record, term(self.run, cmd), after, kind)

    def continuation(self, directory):
        """Recover from an ordered, verified prefix. Never replay a Started permission.

        A Start returned here must still win on the controller. After the
        start only an independently recorded result can move the step on.
        """
        phase = self.state.phase
        if phase == "received":
            return Command("Ask", "model")
        if phase == "model-ready":
            return Command("Start", "model", ref=self.actions["Ask"])
        if phase == "send-ready":
            return Command("Start", "send.0", ref=self.actions["Run"])
        try:
            if phase in ("waiting", "model-held"):
                answer = helpers.verify_provider(directory, self.run, self.state.request)
                return Command("Send", "send.0", answer, self.state.request)
            if phase in ("sending", "send-held"):
                result = helpers.verify_inbox(directory, self.run, self.state.action)
                return Command("Result", "send.0", result, self.state.action)
        except (OSError, ValueError, KeyError, TypeError) as exc:
            raise Held(f"{phase}: no matching outcome, do not dispatch") from exc
        return None


def recover(directory):
    """Read a prefix without the original helper journal or any write authority."""
    header, *records = helpers.read(directory / "trace.jsonl")
    require(header.get("protocol") == "staged" and records, "missing staged installation")
    trace = StagedTrace(header["run"], header["mode"])
    for index, record in enumerate(records):
        raw = record["command"]
        require((raw is None) == (index == 0), "expected one initial installation")
        trace.accept(record, Command(**raw) if raw is not None else None)
    return trace.continuation(directory)


def exercise(run, guards, submit):
    """Submit returns (receipt kind, deploy ID, verified external result or None)."""
    def expect(wanted, cmd=None):
        actual, deploy, result = submit(cmd)
        require(actual == wanted, f"expected {wanted}, got {actual}")
        return deploy, result

    expect("Installed")
    hear = Command("Hear", "input", "ping." + run)
    ask = Command("Ask", "model")
    if guards:
        expect("Ignored", ask)
        expect("Ignored", Command("Hear", "input", hear.body, depends=""))
    expect("Received", hear)
    if guards:
        expect("Ignored", hear)
        expect("Ignored", Command("Ask", "model", depends="wrong"))
    request, _ = expect("Ask", ask)
    start = Command("Start", "model", ref=request)
    _, answer = expect("Started", start)
    if guards:
        expect("Ignored", start)
        expect("Held", Command("Unknown", "model", ref=request))
        expect("Ignored", Command("Answer", "model", answer, request))
        expect("Ignored", Command("Result", "send.0", "SUCCESS", request))
        expect("Ignored", Command("Send", "send.0", answer, "other"))
        expect("Ignored", Command("Ask", "model", attempt=2))
    send = Command("Send", "send.0", answer, request)
    action, _ = expect("Run", send)
    claim = Command("Start", "send.0", ref=action)
    if guards:
        expect("Ignored", send)
        expect("Ignored", Command("Result", "send.0", "SUCCESS", action))
    _, result = expect("Started", claim)
    done = Command("Result", "send.0", result, action)
    if guards:
        expect("Ignored", claim)
        expect("Held", Command("Unknown", "send.0", ref=action))
        expect("Ignored", Command("Result", "send.0", result, request))
        expect("Ignored", Command("Result", "send.1", result, action))
    expect("Noted", done)
    if guards:
        expect("Ignored", done)


def drive(directory, checkout, *, guards=False, shard=False):
    directory.mkdir(parents=True, exist_ok=False)
    run = uuid.uuid4().hex
    header = dict(protocol="staged", run=run, guards=guards, mode="shard" if shard else "table")
    trace = StagedTrace(run, header["mode"])
    handler = helpers.provider_handler(checkout)
    journal = Journal(directory, run)
    journal.initialize()
    transport = TestShard(checkout) if shard else None
    table = rows(run)
    helpers.append(directory / "trace.jsonl", header)

    def submit(cmd):
        trace.check_start(cmd)
        if transport:
            record = transport.submit(run, cmd, False, trace.queue, staged=True)
        else:
            after, kind = (trace.state, "Installed") if cmd is None else evaluate(table, trace.state, cmd)
            record = dict(receipt=after.receipt(run, kind), deploy=f"local-{len(trace.seen)+1}",
                          signer="installer", validator=None, block=None, ms=0, status="simulated",
                          term_sha256=digest(term(run, cmd)), queue=trace.queue)
        record["command"] = asdict(cmd) if cmd else None
        helpers.append(directory / "trace.jsonl", record)
        kind = trace.accept(record, cmd)
        print(f'{record["deploy"][:16]} {kind:10} {trace.state.phase:12} {record["ms"]} ms', flush=True)
        result = None
        if kind in ("Ask", "Run"):
            journal.remember(record)
        if kind == "Started":
            permission = "Ask" if cmd.slot == "model" else "Run"
            journal.started(permission, record)
            result = journal.resolve(permission, handler)
        return kind, record["deploy"], result

    exercise(run, guards, submit)
    trace.finish(directory)
    return verify(directory)


def verify(directory):
    """Replay only, using independent fake-service evidence to reconstruct the commands."""
    records = iter(helpers.read(directory / "trace.jsonl"))
    header = next(records, {})
    require(header.get("protocol") == "staged" and type(header.get("guards")) is bool, "wrong header")
    run = header["run"]
    trace = StagedTrace(run, header["mode"])

    def replay(cmd):
        record = next(records, None)
        require(type(record) is dict, "truncated trace")
        kind = trace.accept(record, cmd)
        result = None
        if kind == "Started":
            lookup = helpers.verify_provider if cmd.slot == "model" else helpers.verify_inbox
            result = lookup(directory, run, cmd.ref)
        return kind, record["deploy"], result

    exercise(run, header["guards"], replay)
    require(not list(records), "trailing observations")
    trace.finish(directory)
    return dict(header, observations=len(trace.seen), provider_receipts=1, deliveries=1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--if-checkout", type=Path, default=os.getenv("F1T3R_IF_CHECKOUT", ROOT.parent / "if"))
    parser.add_argument("--shard", action="store_true")
    parser.add_argument("--guards", action="store_true")
    parser.add_argument("--verify", action="store_true")
    parser.add_argument("--recover", action="store_true", help="inspect a prefix without dispatch")
    args = parser.parse_args()
    if (args.verify or args.recover) and (args.guards or args.shard or (args.verify and args.recover)):
        parser.error("choose one read-only operation or a new run")
    if args.recover:
        try:
            cmd = recover(args.directory)
        except Held as exc:
            parser.exit(2, f"held: {exc}\n")
        result = {"proposed": asdict(cmd) if cmd else None}
    elif args.verify:
        result = verify(args.directory)
    else:
        result = drive(args.directory, args.if_checkout, guards=args.guards, shard=args.shard)
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
