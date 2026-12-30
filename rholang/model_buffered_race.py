"""Serial Following fixture for the four-slot race host. No external dispatch."""
import json

from . import (check_replies, model_clients, model_counted, model_flat, model_following,
               model_transcript_worker, model_window)
from .probe import require
from .protocol import check_receipt

A = model_window.A
MODEL = model_following.Following(A, model_window.MODEL.cutoff)
SLOTS = {"agent": "agent", "owner": "owner", "helper": "helper", A: "runner"}
READS = ("DeliveryStatus", "BufferedTurn")


def fixture(run, keys):
    source = MODEL.install(run, model_clients.KEYS, preferred=A)
    source = model_window.bind_slots(source, run, keys, SLOTS)
    # This copy has four distinct writers and no fifth signer. Give A
    # only the two peeks in the script. No runner write path is installed.
    for pattern in ('["BufferedTurn", target, expected]', '["DeliveryStatus", target]'):
        guard = f'["{run}", {pattern}] => {{\n              for (@actor <- role) {{\n                if (actor == "runner")'
        require(source.count(guard) == 1, "unexpected runner guard")
        source = source.replace(guard, guard.replace('"runner"', f'"{A}"'))
    require(source.count('"uri": uri') == 1, "unexpected installation receipt")
    source = source.replace('"uri": uri', '"uri": uri' + model_window.slot_field(keys))
    # Record execution height even on the short Displaced path. No
    # command can supply it. The original reader checks its nested copy.
    source = source.replace('reply!({"run":', 'reply!({"height": height, "run":')
    check_replies.check(source)

    def cell(state):
        fields = [*state[:3], [state[3], state[-1]]]
        return "  cell!(" + ", ".join(map(json.dumps, model_flat.pack(fields))) + ") |"

    initial = cell(MODEL.initial())
    seed = [*model_window.repaired(run), []]
    require(source.count(initial) == 1 and seed[4:] == MODEL.initial()[4:], "unexpected initial stores")
    return source.replace(initial, cell(seed)), seed


def exercise(run, seed, batch):
    state, last, heights = seed, 0, []

    def issue(actor, signal, expected):
        nonlocal state, last
        # The original linked table calls the two observation roles runner.
        slot = SLOTS[A if actor == "runner" else actor]
        (receipt, writer), = batch([(slot, signal)])
        at = receipt.get("height")
        require(type(at) is int and last <= at < MODEL.cutoff, "invalid execution height")
        kind, state, effect, details = MODEL.transition(
            state, actor, model_counted.convert(signal, expand=True), writer, run=run, height=at, preferred=A)
        require(kind == expected, f"unexpected reference transition {kind} for {expected}")
        want = dict(run=run, kind=kind, height=at, effect=effect, details=details)
        if kind not in (*READS, "QueryAttempt"):
            want.update(state=state[:3])
        check_receipt(receipt, model_flat.pack(want))
        heights.append([writer, kind, at])
        last = at
        return {k: v for k, v in receipt.items() if k != "height"}, writer

    def attempt():
        reply, read = issue(A, ["QueryAttempt"], "QueryAttempt")
        return dict(receipt=reply, run=run, read=read, client=A, records=[])

    def hold(position, event, step):
        session = model_flat.live_start(attempt())
        won, model = issue(A, next(session), "ModelStarted")
        after = attempt()
        session.send((model, won, after))  # validate the winner, discard the request
        session.close()
        body = json.dumps(model_transcript_worker.response(model)).encode()
        answer = model_flat.answer(receipt=after["receipt"], run=run, read=after["read"],
                                   client=A, status=200, data=body)
        noted, note = issue(A, answer, "Note")
        offer = noted["state"][2][1]
        require(offer == ["send.0", "fixture", event, step, answer[1], seed[1][1], note, ["Ids", ["A", "C"]]],
                "different repaired reply")
        _, send = issue("helper", ["Start", offer], "Started")
        _, held = issue("owner", ["Unknown", offer, send], "Held")
        # A scripted owner statement is never evidence of actual delivery.
        return [position, step, model], held, ["Confirm", held, [["Accepted", run, offer, send]]]

    _, event = issue("agent", ["Event", model_flat.pack(seed[0][2][1]), seed[1][1], "query-send"], "Hear")
    _, first = issue("agent", ["Step"], "Ask")
    old, held, confirm = hold(1, event, first)
    _, buffer = issue("agent", ["Buffer", held, "query-send"], "Buffered")
    issue("owner", confirm, "Recorded")
    prompt, _ = issue("agent", ["Step"], "Ask")
    issue("helper", ["Answer", prompt["effect"][1], ["Rests"]], "Pause")
    issue("agent", ["Resume", [held, buffer, "query-send"]], "Hear")
    _, second = issue("agent", ["Step"], "Ask")
    new, _, confirm = hold(2, buffer, second)
    _, decision = issue("owner", confirm, "Recorded")
    _, following = issue("agent", ["Step"], "Ask")
    step_height = last

    status, _ = issue("runner", ["DeliveryStatus", new], "DeliveryStatus")
    right, _ = issue("runner", ["BufferedTurn", old, buffer], "BufferedTurn")
    wrong, _ = issue("runner", ["BufferedTurn", old, event], "BufferedTurn")
    phase = status["details"][1][-1]
    trail = right["details"][1][1]
    require(phase[0] == "OwnerConfirmed" and phase[-1] == decision
            and trail[2] == ["Ask", *phase[1:], following, step_height]
            and wrong["details"][1] == ["Displaced", old, event, buffer], "missing buffered evidence")
    return dict(heights=heights, targets=[old, new], buffer=buffer, following=following)
