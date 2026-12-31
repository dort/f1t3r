"""Unsigned race and serial comparisons on the same repaired MM2 query. No dispatch."""
from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from . import (bound, check_replies, evidence, gslt_probe, helpers, model_assignment, model_clients,
               model_counted, model_flat, model_transcript_worker, task_decision)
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


def settings(scenario):
    if scenario == "ModelAtAsk":
        return model_assignment.AtAsk(A, MODEL.cutoff), A
    require(scenario in ("ModelWindow", "ModelPreferred", "ModelOpen"), "unknown assignment scenario")
    return MODEL, "Either" if scenario == "ModelOpen" else A


def slot_field(keys):
    # Same public identities as the four role arms, in host slot order
    # independent of the order in which signers first appear in the trace.
    return ', "slots": ' + json.dumps(keys, sort_keys=True)


def original_installation(source, keys, recorded_hash):
    """Only a matching signed term can select the earlier serial receipt."""
    field = slot_field(keys)
    previous = source.replace(field, "")
    require(source.count(field) == 1 and digest(previous) == recorded_hash, "unknown signed term for model copy")
    return previous


def bind_slots(source, run, keys, slots):
    """Bind one actor per host slot and remove all unused fixture roles."""
    require(len(slots) == len(keys) and set(slots.values()) == set(keys)
            and slots.keys() <= model_clients.KEYS.keys(), "invalid model slots")
    for role, key in model_clients.KEYS.items():
        arm = f'            "{key}" => role!("{role}")\n'
        require(source.count(arm) == source.count(key) == 1, "unexpected signer route")
        slot = slots.get(role)
        source = source.replace(arm, arm.replace(key, slot.upper() + "_PK") if slot else "")
    return bound.bind_signers(source, run, keys, runner=True)


def fixture(run, keys, scenario="ModelWindow"):
    controller, preferred = settings(scenario)
    source = controller.install(run, model_clients.KEYS, preferred=preferred)
    source = bind_slots(source, run, keys, SLOTS)
    # Expose the same block channel observation even for an Ignored Start.
    # Neither the caller nor the host can put a height in the command.
    reply = '"kind": kind, "state": [after, chosen, waiting]'
    require(source.count(reply) == 1, "unexpected command reply")
    source = source.replace(reply, '"height": height, ' + reply)
    if scenario != "ModelWindow":
        # The runner first submits at the very end. A stopped run still
        # needs all four public identities to recheck the installation.
        uri = '"uri": uri'
        require(source.count(uri) == 1, "unexpected installation receipt")
        source = source.replace(uri, uri + slot_field(keys))
    check_replies.check(source)

    def cell(state):
        return "  cell!(" + ", ".join(map(json.dumps, model_flat.pack(state[:4]))) + ") |"

    initial = cell(controller.initial())
    require(source.count(initial) == 1, "unexpected initial cell")
    seed = repaired(run)
    return source.replace(initial, cell(seed)), seed


def exercise(run, seed, batch, scenario="ModelWindow"):
    controller, preferred = settings(scenario)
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
        require(type(height) is int and last <= height < controller.cutoff, "invalid execution height")
        kind, after, effect, details = controller.transition(
            state, actor, model_counted.convert(command, expand=True), deploy, run=run, height=height, preferred=preferred)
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
    racing = scenario == "ModelWindow"
    if scenario == "ModelAtAsk":
        # One assigned recipient in the timing baseline. No Start and no
        # inferred client submission. Check the read against the actual Ask.
        winner, index = A, 0
        after = read(A)
        claim = controller.confirm(asked, step, after)
        writer, request_body = claim["key"][1], claim["request_body"]
    else:
        if racing:
            index, session, won, writer = compete(through, read, batch, accept)
        else:
            index = 0
            session = model_flat.live_start(read(A))
            won, writer = issue(A, next(session), "ModelStarted")
        winner = model_clients.CLIENTS[index]
        after = read(winner)
        ordinary = {k: v for k, v in won.items() if k != "height"}
        request = session.send((writer, ordinary, after))
        session.close()
        request_body = request["payload"].hex()

    data = json.dumps(model_transcript_worker.response(writer)).encode()
    answer = model_flat.answer(receipt=after["receipt"], run=run, read=after["read"], client=winner,
                               status=200, data=data)
    if racing:
        issue(model_clients.CLIENTS[1 - index], answer, "Ignored")
    _, note = issue(winner, answer, "Note")
    if racing:
        issue(winner, answer, "Ignored")
    history, lookup = issue("runner", ["ModelHistory", []], "ModelHistory")
    proof = model_flat.recover(receipt=history, run=run, read=lookup, target=[])
    require(proof["key"] == [step, writer] and proof["client"] == winner and proof["note"] == note
            and proof["spent"] == 1 and proof["value"] == ["Ids", ["A", "C"]] and proof["delivery"] == []
            and proof["request_body"] == request_body and proof["client_response"]["body"] == data.hex()
            and proof["provider"] is None, "history disagrees with the scripted exchange")
    result = dict(winner=winner, queue=index + 1, through=through, heights=heights, note=note,
                  value=proof["value"], spent=proof["spent"], recipe=proof["recipe"])
    if scenario == "ModelAtAsk":
        return dict(result, step=step, grant=writer)
    return dict(result, start=writer)


def prepare_clients(through, read, open_client):
    """Prepare A's Start and give B its own eligible observation of the same Ask."""
    read("runner")
    first = read(A)
    opened = deepcopy(first["receipt"]["details"][2])
    live = open_client(first)
    start = next(live)
    # Observe progress with bounded, read-only commands. Never submit a
    # Start on B's behalf before B itself sees an eligible open question.
    for _ in range(model_clients.WINDOW + 1):
        before = read(B)
        # A's worker checked this exact open Ask before giving us Start.
        # Stop even a pre-window probe if it already sees a claim or a different job.
        require(before["receipt"]["details"][2] == opened, "question changed while B waited")
        if before["receipt"]["details"][1] > through:
            return live, start, before
    raise ValueError("window still open at the last probe")


def compete(through, read, batch, accept, *, open_client=model_flat.live_start):
    live, start, before = prepare_clients(through, read, open_client)
    sessions = {A: live, B: open_client(before)}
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
    return index, sessions[winner], won, writer
