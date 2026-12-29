"""Unsigned two-client Start race on a repaired MM2 query. No dispatch."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from . import (bound, check_replies, evidence, gslt_probe, helpers, model_clients, model_counted,
               model_flat, model_transcript_worker, task_decision)
from .deploy import digest
from .probe import require
from .protocol import check_receipt, run_id

# Each host slot gets exactly one role on this isolated copy. No signer
# gets the owner, delivery helper or publication worker roles.
SLOTS = {"agent": "agent", "runner": "runner", "clientA": "helper", "clientB": "owner"}
A, B = model_clients.CLIENTS
MODEL = model_flat.Flat(A, 2**31 - 1)  # Keep retirement outside this experiment.


def repaired(run):
    """Replay the synthetic Replace lesson, stopping before its first query."""
    original = digest("model-window:" + run_id(run))[:32]
    require(original != run, "seed and installation must have distinct run IDs")
    header = dict(protocol="task-decision", mode="reference", run=original, keys=evidence.KEYS, choice="Replace")
    with TemporaryDirectory() as tmp:
        path = Path(tmp)
        helpers.append(path / "trace.jsonl", header)
        gslt_probe.execute(path, header)
        _, _, *rows = helpers.read(path / "trace.jsonl")
    roles = {key: role for role, key in evidence.KEYS.items()}
    state = task_decision.initial()
    for row in rows:
        kind, state, *_ = task_decision.transition(
            state, roles[row["signer"]], row["signal"], row["deploy"], run=original)
        require(kind == row["receipt"]["kind"], "different seed transition")
        if kind == "Adopted" and state[1][0] == 2:
            require(state[1][2][3] == "Replace" and not state[2] and state[:3] == row["receipt"]["state"],
                    "missing adopted repair")
            return [*state, *MODEL.initial()[4:]]
    raise ValueError("no repaired query fixture")


def fixture(run, keys):
    source = MODEL.install(run, model_clients.KEYS, preferred=A)
    for role, key in model_clients.KEYS.items():
        arm = f'            "{key}" => role!("{role}")\n'
        require(source.count(arm) == source.count(key) == 1, "unexpected signer route")
        slot = SLOTS.get(role)
        source = source.replace(arm, arm.replace(key, slot.upper() + "_PK") if slot else "")
    source = bound.bind_signers(source, run, keys, runner=True)
    # Expose the same block channel observation even for an Ignored Start.
    # Neither the caller nor the host can put a height in the command.
    reply = '"kind": kind, "state": [after, chosen, waiting]'
    require(source.count(reply) == 1, "unexpected command reply")
    source = source.replace(reply, '"height": height, ' + reply)
    check_replies.check(source)

    def cell(state):
        return "  cell!(" + ", ".join(map(json.dumps, model_flat.pack(state[:4]))) + ") |"

    initial = cell(MODEL.initial())
    require(source.count(initial) == 1, "unexpected initial cell")
    seed = repaired(run)
    return source.replace(initial, cell(seed)), seed


def exercise(run, seed, batch):
    state, last = seed, 0
    heights = []

    def accept(actor, command, result, expected):
        nonlocal state, last
        reply, deploy = result
        match reply:
            case {"kind": "QueryAttempt", "details": [_, height, _]}:
                pass
            case {"kind": "ModelHistory", "details": [_, [height, *_]]}:
                pass
            case {"height": height}:
                pass
            case _:
                raise ValueError("missing execution height")
        require(type(height) is int and last <= height < MODEL.cutoff, "invalid execution height")
        kind, after, effect, details = MODEL.transition(
            state, actor, model_counted.convert(command, expand=True), deploy, run=run, height=height, preferred=A)
        require(kind == expected and effect == ["Quiet"], f"unexpected reference transition {kind}")
        want = dict(run=run, kind=kind, effect=effect, details=details)
        if kind not in ("QueryAttempt", "ModelHistory"):
            want.update(state=after[:3], height=height)
        check_receipt(reply, model_flat.pack(want))
        heights.append([deploy, kind, height])
        state, last = after, height
        return reply, deploy

    def issue(actor, command, expected):
        result, = batch([(SLOTS[actor], command)])
        return accept(actor, command, result, expected)

    def read(actor):
        reply, writer = issue(actor, ["QueryAttempt"], "QueryAttempt")
        return dict(receipt=reply, run=run, read=writer, client=actor, records=[])

    number = model_counted.convert(seed[0][2][1])
    issue("agent", ["Event", number, seed[1][1], "query-send"], "Hear")
    asked, step = issue("agent", ["Step"], "Ask")
    through = asked["state"][2][3]
    require(through == last + model_clients.WINDOW, "wrong preference window")
    read("runner")
    sessions = {A: model_flat.live_start(read(A))}
    start = next(sessions[A])
    # Observe progress with bounded, read-only commands. Never submit a
    # Start on B's behalf before B itself sees an eligible open question.
    for _ in range(model_clients.WINDOW + 1):
        before = read(B)
        if last > through:
            break
    else:
        raise ValueError("window still open at the last probe")
    sessions[B] = model_flat.live_start(before)
    require(next(sessions[B]) == start, "clients disagree on the question")
    pair = batch([(SLOTS[actor], start) for actor in (A, B)])
    # Both were eligible, so an Ignored reply must show the winning
    # claim. Check that serial order regardless of queue order.
    require(sorted(r["kind"] for r, _ in pair) == ["Ignored", "ModelStarted"], "expected exactly one Start")
    index = next(i for i, (r, _) in enumerate(pair) if r["kind"] == "ModelStarted")
    winner, loser = model_clients.CLIENTS[index], model_clients.CLIENTS[1 - index]
    won, writer = accept(winner, start, pair[index], "ModelStarted")
    accept(loser, start, pair[1 - index], "Ignored")
    sessions[loser].close()

    # Only the winner sees the confirmation. Generate bytes for comparison
    # with history, without invoking any outside provider or delivery.
    after = read(winner)
    ordinary = {k: v for k, v in won.items() if k != "height"}
    request = sessions[winner].send((writer, ordinary, after))
    sessions[winner].close()
    data = json.dumps(model_transcript_worker.response(writer)).encode()
    answer = model_flat.answer(receipt=after["receipt"], run=run, read=after["read"], client=winner,
                               status=200, data=data)
    issue(loser, answer, "Ignored")
    _, note = issue(winner, answer, "Note")
    issue(winner, answer, "Ignored")
    history, lookup = issue("runner", ["ModelHistory", []], "ModelHistory")
    proof = model_flat.recover(receipt=history, run=run, read=lookup, target=[])
    require(proof["key"] == [step, writer] and proof["client"] == winner and proof["note"] == note
            and proof["spent"] == 1 and proof["value"] == ["Ids", ["A", "C"]] and proof["delivery"] == []
            and proof["request_body"] == request["payload"].hex() and proof["client_response"]["body"] == data.hex()
            and proof["provider"] is None, "history disagrees with the scripted exchange")
    return dict(winner=winner, queue=index + 1, through=through, heights=heights, start=writer, note=note,
                value=proof["value"], spent=proof["spent"], recipe=proof["recipe"])
