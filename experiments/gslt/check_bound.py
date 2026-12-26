"""Bounded preservation and fault witnesses for the installed three-role rule table.

Run from the root with python3 -B -m experiments.gslt.check_bound.
"""
from collections import deque
from dataclasses import replace
import json

from rholang.bound import Call, LOCAL_KEYS, State, Table, expected
from rholang.staged import Command, Progress

RUN = "1" * 32
KEYS = dict(LOCAL_KEYS, outsider="04" + "9" * 128)
ASK, SEND = "offer.1", "offer.2"
INTENT = expected(RUN)["digest"]


def alphabet():
    normal = [Call("Hear", "input", "ping." + RUN), Call("Ask", "model"),
              Call("Start", "model", ref=ASK), Call("Unknown", "model", ref=ASK),
              Call("Send", "send.0", INTENT, ASK), Call("Start", "send.0", ref=SEND),
              Call("Unknown", "send.0", ref=SEND), Call("Result", "send.0", "SUCCESS", SEND)]
    calls = dict.fromkeys(normal + [Call("Answer", "model", "pong." + RUN, ASK)])
    for cmd in normal:
        for field in [dict(step="other"), dict(call=1), dict(depends=""), dict(attempt=2),
                      dict(version=2), dict(event="other"), dict(route="other"),
                      dict(slot="send.1"), dict(body="wrong"), dict(tool="0" * 64),
                      dict(ref=""), dict(ref="wrong"), dict(ref=ASK), dict(ref=SEND)]:
            calls[replace(cmd, **field)] = None
    return [(role, cmd) for role in KEYS for cmd in calls]


def previous(cmd):
    # The older adapter supplied normalized send text instead of a digest.
    body = "pong." + RUN if cmd.op == "Send" and cmd.body == INTENT else cmd.body
    return Command(cmd.op, cmd.slot, body, cmd.ref, cmd.event, cmd.route,
                   cmd.depends, cmd.version, cmd.attempt)


def compare(table):
    """Check every edge, including refusals, and keep a shortest distinguishing prefix."""
    events = alphabet()
    queue = deque([(State(), Progress(), [])])
    visited = set()
    graph = {}
    accepted = tightened = 0
    while queue:
        state, prior, path = queue.popleft()
        if (state, prior) in visited:
            continue
        visited.add((state, prior))
        graph[state] = set()
        for role, cmd in events:
            # Distinct abstract identities for the one model and one send.
            deploy = {"Ask": ASK, "Send": SEND}.get(cmd.op, "other")
            new, kind = table.apply(state, KEYS[role], cmd, deploy)
            wanted, receipt = state.predict(RUN, role, cmd, deploy)
            old, was = prior.step(RUN, previous(cmd))
            label = [role, cmd.op, cmd.slot, cmd.ref]
            if (new, kind) != (wanted, receipt):
                return {"path": path + [label], "last": cmd.fields(RUN),
                        "expected": [receipt, wanted.phase], "observed": [kind, new.phase]}
            if kind == "Ignored":
                # A newly rejected event stutters in the protected protocol.
                tightened += was != "Ignored"
                continue
            if (kind, new.phase) != (was, old.phase):
                raise AssertionError(("changed authorized projection", path, label))
            accepted += 1
            graph[state].add(new)
            queue.append((new, old, path + [label]))
    # Existential progress with a cooperating sender, never a deadline claim.
    can_finish = {s for s in graph if s.phase == "done"}
    while True:
        extra = {s for s, ends in graph.items() if ends & can_finish} - can_finish
        if not extra:
            break
        can_finish.update(extra)
    if not can_finish or set(graph) != can_finish:
        raise AssertionError("lost continuation")
    return dict(states=len(visited), events=len(events), checks=len(visited) * len(events),
                accepted=accepted, tightened=tightened, can_finish=len(can_finish))


def broken(fault):
    table = Table(RUN, LOCAL_KEYS)
    start = (KEYS["helper"], "model-ready", "Start", "model", "")
    held = (KEYS["helper"], "send-held", "Result", "send.0", "SUCCESS")
    if fault == "wrong signer":
        table.rules[(KEYS["agent"], *start[1:])] = table.rules[start]
    elif fault == "wrong grant":
        # Keep the normal claim working. This fault accepts an extra stale claim.
        apply = table.apply

        def unsafe(state, signer, cmd, deploy):
            if (signer, state.phase, cmd.op, cmd.slot, cmd.body) == start and cmd.ref == "wrong":
                cmd = replace(cmd, ref=state.request)
            return apply(state, signer, cmd, deploy)
        table.apply = unsafe
    elif fault == "lost late receipt":
        del table.rules[held]
    else:
        raise ValueError(fault)
    return table


FAULTS = {"wrong signer": 3, "wrong grant": 3, "lost late receipt": 7}


def main():
    result = compare(Table(RUN, LOCAL_KEYS))
    if "path" in result:
        raise AssertionError(result)
    print(json.dumps(result, sort_keys=True))
    for fault, length in FAULTS.items():
        witness = compare(broken(fault))
        if len(witness["path"]) != length:
            raise AssertionError(witness)
        print(fault, json.dumps(witness))


if __name__ == "__main__":
    main()
