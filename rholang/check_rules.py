"""Differential check of the literal match table in controller.rho.

This reads only the match arms, including their assignments to change.
The outer identity, name binding, scheduling and settlement need a real node.
"""
from collections import deque
from dataclasses import replace
import re

from .protocol import Event, SOURCE, State


# The finite table intentionally uses only integers, token strings, wildcards
# and references to these variables. Never evaluate arbitrary source code.
COLUMNS = ("phase", "op", "version", "attempt", "slot", "body")
VARIABLES = ("phase", "seen", "origin", "prompt", "answer", "event", "route", "body")
ARM = re.compile(r'\s*(\[[^\]]+\]|_)\s*=>\s*change!\(([^()]+)\)')


def fields(raw, pattern):
    parts = tuple(x.strip() for x in raw.split(","))
    if len(parts) != 6:
        raise ValueError(f"expected six fields: {raw}")
    for token in parts:
        if re.fullmatch(r'"[A-Za-z0-9.]*"|[0-9]+', token):
            continue
        if (token == "_" if pattern else token in VARIABLES):
            continue
        raise ValueError(f"unsupported field: {token}")
    return parts


def read_table(source):
    header = "match [" + ", ".join(COLUMNS) + "] {"
    if source.count(header) != 1:
        raise ValueError("expected exactly one decision table")
    text = source.split(header)[1].split("}", 1)[0].strip()
    rows = []
    while text:
        arm = ARM.match(text)
        if not arm:
            raise ValueError(f"unsupported arm: {text}")
        pattern, output = arm.groups()
        cells = ("_",) * 6 if pattern == "_" else fields(pattern[1:-1], True)
        rows.append((cells, fields(output, False)))
        text = text[arm.end():].strip()
    if not rows or rows[-1][0] != ("_",) * 6:
        raise ValueError("no default arm")
    return rows


def value(token, bindings):
    if token.startswith('"'):
        return token[1:-1]
    return int(token) if token.isdecimal() else bindings[token]


def table_step(rows, state, cmd):
    # The outer binding guard is an assumption, outside the table.
    if state.phase != "idle" and (cmd.event, cmd.route) != (state.event, state.route):
        return state, "Ignored", None
    bindings = dict(phase=state.phase, seen=state.event, origin=state.route,
                    prompt=state.prompt, answer=state.answer, event=cmd.event,
                    route=cmd.route, body=cmd.body)
    inputs = (state.phase, cmd.op, cmd.version, cmd.attempt, cmd.slot, cmd.body)
    for i, (pattern, output) in enumerate(rows):
        if all(t == "_" or value(t, {}) == actual for t, actual in zip(pattern, inputs)):
            kind, *after = [value(t, bindings) for t in output]
            return State(*after), kind, i
    raise AssertionError("no transition")


def alphabet():
    commands = [Event("Hear", "ping"), Event("Hear", "second"),
                Event("Answer", "pong"), Event("Answer", "late"),
                Event("Unknown"), Event("Unknown", "bad"), Event("Inspect"),
                Event("Result", "SUCCESS", slot="send.0"),
                Event("Result", "FAIL", slot="send.0")]
    for cmd in commands:
        yield cmd
        for mutant in (dict(event="other"), dict(route="other"), dict(attempt=2),
                       dict(version=2), dict(slot="send.1"),
                       dict(slot="model" if cmd.slot != "model" else "send.0")):
            yield replace(cmd, **mutant)


def check(source):
    """Explore every reachable state over a finite alphabet, retaining a shortest witness."""
    rows = read_table(source)
    pending = deque([(State(), ())])
    seen = {State()}
    covered = set()
    tested = 0
    commands = tuple(alphabet())
    while pending:
        state, trace = pending.popleft()
        for command in commands:
            expected = state.advance(command)
            after, kind, arm = table_step(rows, state, command)
            tested += 1
            if (after, kind) != expected:
                raise AssertionError(f"witness {trace + (command,)}: got {(after, kind)}, expected {expected}")
            if arm is not None:
                covered.add(arm)
            if after not in seen:
                pending.append((after, trace + (command,)))
                seen.add(after)
    if len(covered) != len(rows):
        raise AssertionError(f"unexercised arms: {set(range(len(rows))) - covered}")
    return len(seen), len(commands), tested, len(covered)


if __name__ == "__main__":
    print("Local table check: %d states, %d commands, %d transitions, %d arms" %
          check(SOURCE.read_text(encoding="utf-8")))
