"""A per-input Start limit and positional history on a separate MM2 refusal copy."""
from dataclasses import dataclass
import json
from pathlib import Path

from . import check_replies, model_clients, model_outage, model_refusal
from .probe import require


def initial():
    return [*model_clients.initial(), [0, [], {}, []], {}]


def uses_sends(deliveries):
    # Route exists only on descendants of ModelSends. Neither reserved
    # name is a hex deploy ID. A missing Send there is not an empty grant.
    return "Send" in deliveries or "Route" in deliveries


def live_delivery(deliveries, step):
    """ModelSends keeps one live Send. Earlier installations key helper claims by Step."""
    return deliveries.get("Send") if uses_sends(deliveries) else deliveries.get(step, [])


def lookup(index, slots, target):
    count, head, deliveries, _ = index
    match target:
        case []:
            position, key = count, head
        case [int(position), str(step), str(start)] if type(position) is int:
            key = [step, start]
        case _:
            return []
    if not 0 < position <= count:
        return []
    actual, previous, record, body = slots[position]
    if actual != key:
        return []
    if uses_sends(deliveries):
        # ModelSends seals every displaced head, including a report
        # without a send. Select the layout from the live index, never
        # from the availability of the private slots. Deploy IDs are hex.
        saved = [head, deliveries.get("Send")] if position == count else slots["sends"][position]
        if not isinstance(saved, list) or len(saved) != 2 or saved[0] != key:
            return []
        claim = saved[1]
    else:
        claim = deliveries.get(key[0], [])
    return [previous, [key[0], record, claim, body]]


@dataclass(frozen=True)
class Allowance:
    limit: int
    initial = staticmethod(initial)

    def __post_init__(self):
        require(type(self.limit) is int and 0 < self.limit < 2**63, "invalid fixture allowance")

    def install(self, run, keys, *, preferred):
        source = model_refusal.install(run, keys, preferred=preferred)
        layer = Path(__file__).with_suffix(".rho").read_text()
        layer = layer.replace("LIMIT", str(self.limit)).replace("REFUSAL", json.dumps(model_outage.REFUSED))
        # Share the original checks for identity, assignment, the repaired
        # tool and delivery. Only the private archive has a new layout.
        def section(filename, start, end):
            text = Path(__file__).with_name(filename).read_text()
            return text[text.index(start):text.index(end)]

        for old, new in (
            ("archive!([[], {}])", "archive!([0, [], {}, []])"),
            ("modelStep, govern,", "modelStep, reserveModel, summarize, refusalStep, govern,"),
            (section("model_refusal.rho", "  // Public QueryAttempt", "  // Fixture only."), ""),
            ("  contract govern(", "  contract refusalStep("),
            (section("model_index.rho", "  // The cell admits", "  // Only the latest entry"), layer),
            ('''out!("ModelStarted", facts, store,
                   ["ModelJob", job.nth(1), preferred, through, [actor, identity, height], recipe],
                   ["Quiet"], [identity, n, input, ask, [store.nth(1), recipe], actor, height])''',
             '''reserveModel!(input, ask, facts, store, job,
                            ["ModelJob", job.nth(1), preferred, through, [actor, identity, height], recipe],
                            [identity, n, input, ask, [store.nth(1), recipe], actor, height], *out)'''),
            ('''archive!([index.nth(0), index.nth(1).set(step,
                                [index.nth(0).nth(1), ["helper", identity, height]])])''',
             '''archive!([index.nth(0), index.nth(1),
                                index.nth(2).set(step, ["helper", identity, height]), index.nth(3)])'''),
            ("@job, @decisions <<- cell)", "@job, @decisions <<- cell & @index <<- archive)"),
            ("readAttempt!(facts, store, job, decisions, *result)",
             "readAttempt!(facts, store, job, decisions, index, *result)"),
            ("result!([height, target, previous, entry.nth(1)])",
             "result!([height, target, index.nth(0), previous, entry.nth(1)])"),
        ):
            require(source.count(old) == 1, f"unexpected refusal copy near {old}")
            source = source.replace(old, new)
        check_replies.check(source)
        return source

    def transition(self, state, actor, signal, deploy, *, run, height, preferred):
        """Use the prior table on the live job and current head only."""
        require(type(height) is int and height >= 0 and preferred in ("Either", *model_clients.CLIENTS),
                "invalid fixture")
        *live, index, slots = state
        count, head, deliveries, budget = index
        ignored = "Ignored", state, ["Quiet"], []
        if len(signal) == 2 and signal[0] == "ModelHistory":
            if actor != "runner":
                return ignored
            found = lookup(index, slots, signal[1])
            view = [height, signal[1], count, *found] if found else []
            return "ModelHistory", state, ["Quiet"], [deploy, view]

        # The model's adapter gives the existing Note and delivery checks
        # the same snapshot as the positional peek in the contract.
        current, entries = {}, {}
        # Live model commands need the current adoption and budget.
        # Appending an outcome links the old key without reading its slot.
        needs_head = (signal[:1] in (["Start"], ["ModelTranscript"])
                      or (signal == ["QueryAttempt"] and live[2][:1] == ["Reported"]))
        if head and needs_head:
            step, start = head
            claim = live_delivery(deliveries, step)
            current[step] = [start, claim]
            entries[step, start] = slots[count][1:]
        kind, after, effect, details = model_refusal.transition(
            [*live, [head, current], entries], actor, signal, deploy, run=run, height=height, preferred=preferred)
        if kind == "ModelStarted":
            event, step = details[2:4]
            spent, prior = (budget[1], budget[4]) if budget and budget[0] == event else (0, [])
            if spent >= self.limit:
                return ignored
            budget = [event, spent + 1, self.limit, [step, deploy], prior]
        elif kind == "Ask" and live[2][:1] == ["Reported"]:
            if (not budget or budget[0] != live[2][1] or budget[3] != live[2][2:4]
                    or budget[1] >= budget[2]):
                return ignored
        elif kind == "ModelReported" or kind == "Note" and live[2][:1] == ["ModelJob"]:
            # Preserve the Step uniqueness check from model_index.append.
            require(not head or after[4][0][0] != head[0], "reused Step deploy ID")
            head = after[4][0]
            count += 1
            entry = after[5][tuple(head)]
            slots = {**slots, count: [head, *entry]}
            if kind == "ModelReported" and entry[-1] == model_outage.REFUSED:
                last = [head, deploy, height]
                prior = budget[4]
                summary = [prior[0] + 1, prior[1], last] if prior else [1, last, last]
                budget = [*budget[:4], summary]
        elif kind == "Started" and live[1][3]:
            deliveries = {**deliveries, head[0]: after[4][1][head[0]][1]}
        elif kind == "QueryAttempt" and live[2][:1] == ["Reported"]:
            details = [deploy, height, [*details[2], count, budget]]
        return kind, [*after[:4], [count, head, deliveries, budget], slots], effect, details


if __name__ == "__main__":
    print(Allowance(3).install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
