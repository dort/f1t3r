"""Shared four-slot MM2 scripts. No signer, network or outside dispatch."""
import json

from . import check_replies, model_clients, model_counted, model_flat, model_transcript_worker, model_window
from .probe import require
from .protocol import check_receipt

A = model_window.A
SLOTS = {"agent": "agent", "owner": "owner", "helper": "helper", A: "runner"}


def fixture(run, keys, controller, patterns, *, install=None):
    # A storage comparison can use a different installation with the
    # same live seed and independent reference table.
    render = controller.install if install is None else install
    source = render(run, model_clients.KEYS, preferred=A)
    source = model_window.bind_slots(source, run, keys, SLOTS)
    # These copies have four distinct writers and no fifth signer. Give A
    # only the named peeks. No runner write path is installed.
    for pattern in patterns:
        guard = f'["{run}", {pattern}] => {{\n              for (@actor <- role) {{\n                if (actor == "runner")'
        require(source.count(guard) == 1, "unexpected runner guard")
        source = source.replace(guard, guard.replace('"runner"', f'"{A}"'))
    require(source.count('"uri": uri') == 1, "unexpected installation receipt")
    source = source.replace('"uri": uri', '"uri": uri' + model_window.slot_field(keys))
    return seeded_copy(source, run, controller)


def seeded_copy(source, run, controller):
    """Install the same Replace lesson with either four slots or the original distinct roles."""
    # The receipt and the reader's nested copy use the execution height.
    source = source.replace('reply!({"run":', 'reply!({"height": height, "run":')
    check_replies.check(source)

    def cell(state):
        # The table ends in [steps, trail] or just [trail]. Rholang
        # stores the trail first in the private decision journal.
        fields = [*state[:3], [state[3], *reversed(state[6:])]]
        return "  cell!(" + ", ".join(map(json.dumps, model_flat.pack(fields))) + ") |"

    empty = controller.initial()
    initial = cell(empty)
    seed = [*model_window.repaired(run), *empty[6:]]
    require(source.count(initial) == 1 and seed[4:] == empty[4:], "unexpected initial stores")
    return source.replace(initial, cell(seed)), seed


class Script:
    def __init__(self, run, seed, batch, controller, reads):
        self.run, self.state, self.batch = run, seed, batch
        self.controller, self.reads = controller, reads
        self.repair = seed[1][1]
        self.heights = []

    def issue(self, actor, signal, expected):
        slot = SLOTS[A if actor == "runner" else actor]
        (receipt, writer), = self.batch([(slot, signal)])
        self.verify(actor, signal, receipt, writer, expected)
        return {k: v for k, v in receipt.items() if k != "height"}, writer

    def verify(self, actor, signal, receipt, writer, expected=None):
        """Check the actual wire reply even when another script drives the commands."""
        at = receipt.get("height")
        last = self.heights[-1][2] if self.heights else 0
        require(type(at) is int and last <= at < self.controller.cutoff, "invalid execution height")
        kind, after, effect, details = self.controller.transition(
            self.state, actor, model_counted.convert(signal, expand=True), writer, run=self.run, height=at, preferred=A)
        if expected is not None:
            require(kind == expected, f"unexpected reference transition {kind} for {expected}")
        want = dict(run=self.run, kind=kind, height=at, effect=effect, details=details)
        if kind not in (*self.reads, "QueryAttempt"):
            want.update(state=after[:3])
        check_receipt(receipt, model_flat.pack(want))
        self.state = after
        self.heights.append([writer, kind, at])

    def attempt(self):
        reply, read = self.issue(A, ["QueryAttempt"], "QueryAttempt")
        return dict(receipt=reply, run=self.run, read=read, client=A, records=[])

    def claim(self):
        session = model_flat.live_start(self.attempt())
        won, model = self.issue(A, next(session), "ModelStarted")
        after = self.attempt()
        request = session.send((model, won, after))
        session.close()
        return model, request, after

    def hold(self, position, event, step):
        model, _, after = self.claim()
        body = json.dumps(model_transcript_worker.response(model)).encode()
        answer = model_flat.answer(receipt=after["receipt"], run=self.run, read=after["read"],
                                   client=A, status=200, data=body)
        noted, note = self.issue(A, answer, "Note")
        offer = noted["state"][2][1]
        require(offer == ["send.0", "fixture", event, step, answer[1], self.repair, note, ["Ids", ["A", "C"]]],
                "different repaired reply")
        _, send = self.issue("helper", ["Start", offer], "Started")
        _, held = self.issue("owner", ["Unknown", offer, send], "Held")
        # A scripted owner statement is never evidence of actual delivery.
        return [position, step, model], held, ["Confirm", held, [["Accepted", self.run, offer, send]]]
