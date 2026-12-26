"""Finite exploration of queue placement in the three-turn Python reference."""
from collections import deque
from dataclasses import asdict, replace
import json

from rholang.turns import State, packages
from .task_changes import encode


def events(s):
    """Use one fresh symbolic deploy name per position and transition that stores it."""
    base, successor, last = packages()
    yield "agent", s.call("Hear", target=s.pending or s.active, body="open_tasks"), "request"
    yield "agent", s.call("Queue", target=successor if s.version == 1 else last, ref=s.request), "queue"
    yield "agent", s.call("AddD"), "add"
    yield "owner", s.call("Rollback", target=base), "rollback"
    for slot, ref, start in (("model", s.request, s.model_start), ("send.0", s.action, s.send_start)):
        yield "helper", s.call("Start", ref=ref, body=slot), slot
        yield "owner", s.call("Unknown", ref=ref, claim=start, body=slot), "unknown"
    yield "helper", s.call("Answer", ref=s.request, claim=s.model_start, body="open_tasks"), "action"
    yield "helper", s.call("Finish", ref=s.action, claim=s.send_start, body="SUCCESS"), "finish"


def key(state):
    return encode(asdict(state))


def explore(predict=State.predict):
    """Find a shortest violation, including queues that can never reach another intake."""
    work = deque([(State(), [])])
    graph, complete = {}, set()
    accepted = checks = diamonds = 0
    while work:
        s, path = work.popleft()
        here = key(s)
        if here in graph:
            continue
        graph[here] = set()
        if s.phase == "idle" and len(s.history) == 3 and not s.pending:
            complete.add(here)
        options = [(role, cmd, f"{name}.{len(s.history)}") for role, cmd, name in events(s)]
        transitions = [(event, *predict(s, *event)) for event in options]
        checks += len(transitions)
        if s.phase == "idle" and s.pending and not any(kind == "Activated" for _, _, kind in transitions):
            return dict(fault="stranded proposal", path=path)
        for event, after, kind in transitions:
            role, cmd, deploy = event
            step = path + [kind]
            if kind == "Ignored":
                if after != s:
                    return dict(fault="ignored command mutated state", path=step)
                continue
            accepted += 1
            if s.phase != "idle" and (s.active, s.version, s.rows) != (after.active, after.version, after.rows):
                return dict(fault="changed running step", path=step)
            if kind == "Queued":
                if after != replace(s, pending=cmd.target) or s.pending:
                    return dict(fault="queue overwrote state", path=step)
                # A queue and an internal transition should commute until completion.
                for other, middle, label in transitions:
                    if label in ("Started", "Held", "Selected"):
                        left, left_kind = predict(after, *other)
                        right, right_kind = predict(middle, role, cmd, deploy)
                        if left != right or left_kind != label or right_kind != "Queued":
                            return dict(fault="queue timing changed behaviour", path=step + [label])
                        diamonds += 1
            if kind == "Finished":
                record = [len(s.history), s.version, s.active, s.request, s.model_start,
                          s.action, s.send_start, s.ids]
                if after.history != s.history + [record] or after.pending != s.pending:
                    return dict(fault="lost outcome or proposal", path=step)
            elif after.history != s.history:
                return dict(fault="rewrote history", path=step)
            if kind == "Activated" and (after.active != s.pending or after.version != s.version + 1 or after.pending):
                return dict(fault="wrong activation", path=step)
            if kind == "Restored" and (after.pending or after.rows != s.rows or after.version != s.version + 1):
                return dict(fault="unsafe rollback", path=step)
            graph[here].add(key(after))
            work.append((after, step))

    # Existential continuation assumes delivery of matching evidence for every held effect.
    can_finish = complete.copy()
    while True:
        before = len(can_finish)
        can_finish.update(source for source, targets in graph.items() if targets & can_finish)
        if len(can_finish) == before:
            break
    return dict(states=len(graph), checks=checks, accepted=accepted, commuting_pairs=diamonds,
                complete=len(complete), can_finish=len(can_finish))


if __name__ == "__main__":
    result = explore()
    print(json.dumps(result))
    raise SystemExit(int("fault" in result or result["can_finish"] != result["states"]))
