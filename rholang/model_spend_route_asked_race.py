"""Unsigned RouteAsked comparison. Seed through Confirm 41, then lose the local receipts."""
from contextlib import closing
from copy import deepcopy

from . import model_body, model_flat, model_repair_race as repair, model_spend_route as routed
from . import model_spend_route_asked as asked
from .probe import require
from .protocol import check_receipt

MODEL = asked.MODEL
A = repair.A
# All owner decisions predate the installation. No host slot can make another.
SLOTS = {"ModelSpendRouteAsked": {"agent": "agent", "runner": "runner", "helper": "helper", A: "owner"}}
READS = ("RouteAsked", "SpendPrior", "PastPage", "RepairPage", "PastPair")


class Prefix(repair.Script):
    """Replay the earlier MM2 lessons and bind every synthetic grant to its signer's route."""
    def __init__(self, run, seed, *, controller):
        super().__init__(run, seed, None, controller=controller)
        self.verdicts, self.requests = [], []

    def issue(self, actor, signal, expected):
        if signal[0] != "StartModel":
            return super().issue(actor, signal, expected)
        command = [*signal[:4], [*signal[4], routed.ROUTES[actor]]]
        reply, writer = super().issue(actor, command, expected)
        self.verdicts.append(deepcopy(reply["details"]))
        # Project the checked win for the earlier warm worker.
        require(reply["details"][4] == command[4], "different reservation")
        reply["details"][4] = signal[4]
        return reply, writer

    def grant(self):
        live, refs, payload = super().grant()
        self.requests.append(payload)
        return live, refs, payload

    def through_35(self):
        self.turns(release=True)
        self.lesson()
        self.turn()
        for _ in range(2):
            self.turn(release=True)

    def hold_41(self):
        self.through_35()
        self.turn(release=True)
        self.ask()
        self.release()
        live, refs, _ = self.grant()
        with closing(live):
            answer = live.send((200, model_body.response_bytes(model_body.reports(refs[-1])[0])))
        noted, _ = self.issue(A, answer, "Note")
        offer = noted["state"][2][1]
        _, send = self.issue("helper", ["Start", offer], "Started")
        _, hold = self.issue("owner", ["Unknown", offer, send], "Held")
        return hold, offer, send


def fixture(run, keys, scenario):
    source, seed = repair.initial_copy(run, keys, SLOTS[scenario], MODEL)
    prefix = Prefix(run, seed, controller=MODEL)
    hold, offer, send = prefix.hold_41()
    prefix.issue("agent", ["Buffer", hold, "query-send"], "Buffered")
    prefix.issue("owner", ["Confirm", hold, [["Accepted", run, offer, send]]], "Recorded")
    state = prefix.state
    require(state[4][0] == 18 and len(state[-1]) == 14 and len(state[7][1]) == 2
            and model_flat.pack(state[5]["routes"]) == dict(enumerate(prefix.verdicts, 1)),
            "incomplete route prefix")
    return repair.write_checkpoint(source, state), state


def late_command(state):
    start, n, event, step, (repair_id, recipe, route), actor, _ = model_flat.pack(state[5]["routes"][17])
    require(n == ["Number", 40] and actor == A and route == routed.ROUTES[A], "wrong prior grant")
    return ["AnswerModel", n, event, step, [repair_id, recipe], start, ["Wants", "open_tasks"],
            model_body.reports(start)[1]]


def exercise(run, seed, batch, scenario):
    def submit(commands):
        return batch([(SLOTS[scenario][actor], signal) for actor, signal in commands])

    script = repair.Script(run, seed, submit, controller=MODEL, reads=READS)
    saved, rows, _ = seed[7]
    local, step = script.issue("agent", ["Step"], "Ask")
    require(script.heights[-1][2] >= rows[-1][2], "execution before synthetic confirmation")
    answer = late_command(seed)
    late, _ = script.issue(A, answer, "LateAnswer")
    script.issue(A, answer, "Ignored")
    paused, pause = script.issue("helper", ["Answer", local["effect"][1], ["Rests"]], "Pause")
    _, resume = script.issue("agent", ["Resume", saved], "Hear")
    empty, _ = script.issue("runner", ["RouteAsked"], "RouteAsked")
    require(empty["details"][1] == [], "question appeared before Step")
    _, ask = script.issue("agent", ["Step"], "Ask")
    ask_at = script.heights[-1][2]

    # Only the comparison below sees the actual commands and earlier verdicts.
    reads = []
    proof = asked.recover(run, script.checked_reads, reads, capacity=repair.CAPACITY)
    current = proof["asked"]
    first, second = proof["first"], proof["second"]
    path = [[kind, ref, at] for ref, kind, at in script.heights if ref in (step, pause, resume)]
    check_receipt(dict(trail=proof["heard"]["buffer"], cursor=proof["heard"]["checkpoint"],
                       late=first["late"], step=current["step"], asked=current["asked"], source=current["source"]),
                  dict(trail=[saved, rows + path, []], cursor=paused["details"][0],
                       late=late["details"], step=ask, asked=ask_at, source=saved[1]))
    require(len(reads) == 17 and current["assignment"][2] == [] and len(current["context"][3]) == 71
            and first["status"] == "Released" and second["status"] == "Archived"
            and all(item["model_route"] == routed.ROUTES[A] and item["destination"] == "Unknown"
                    for item in (first, second)), "wrong recovered question or grants")
    return dict(heights=script.heights, reads=len(reads), local=step, late=late["details"][0],
                pause=pause, resume=resume, ask=ask,
                request_bytes=[len(bytes.fromhex(item["request_body"])) for item in (first, second)])
