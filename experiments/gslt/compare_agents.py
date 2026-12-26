"""Compare the old agent and proposed copies over bounded histories, without executing effects."""
from itertools import product
import json

from rholang import gslt

# Each alternative is a scripted model response. Results come from the script too.
REPLIES = [["Rests"], ["Wants", "recall"], ["Wants", "lookup"], ["Says", "recall"], ["Says", "other"]]


def memories(history):
    """Independently read the observable memory in newest-first order."""
    rows = []
    while history != ["Nil"]:
        if history[0] != "Add":
            raise ValueError("unknown memory constructor")
        rows.append(history[1])
        history = history[2]
    return rows


def input_step(facts, event):
    heard = gslt.reduce("agent", facts, ["Event", event])
    ask = gslt.reduce("agent", heard[1], ["Step"])
    if heard[0] != "Hear" or ask[0] != "Ask" or ask[2] != ["AskModel", facts[2][1], heard[1][3][1]]:
        raise ValueError("input did not issue exactly the expected symbolic request")
    return ask[1]


def seed(script):
    """Build a reachable state by running the six rules rather than synthesizing Past."""
    facts = gslt.initial()
    for i, reply in enumerate(script):
        model = input_step(facts, f"event.{i}")
        n = model[4][1]
        kind, facts, _, _ = gslt.reduce("helper", model, ["Answer", n, reply])
        if kind == "Act":
            facts = gslt.reduce("helper", facts, ["Result", n, reply[1], "fixture"])[1]
        if facts[1] == ["Turn", ["Think"]]:
            model = gslt.reduce("agent", facts, ["Step"])[1]
            facts = gslt.reduce("helper", model, ["Answer", model[4][1], ["Rests"]])[1]
        if facts[1] != ["Turn", ["Rest"]]:
            raise ValueError("script did not return to rest")
    return facts


def inspect(snapshot, rule):
    """Compare projected effects, data, and the continuation a rule leaves behind."""
    classification, answer, original, augmentation, alternate = gslt.compare(snapshot, rule)
    trigger, name, (_, tag) = rule[1:]
    baseline = {"Wants": "Act", "Says": "Nag", "Invoke": "Ignored"}[trigger]
    if original[0][0] != baseline or classification != ("Fresh" if trigger == "Invoke" else "Overlap"):
        return "wrong classification"
    model = input_step(snapshot, "sample")
    rows = memories(model[3][1])
    values = [row[1] for row in rows if row[0] == tag]
    evidence = ["Collected", tag, values]
    if augmentation and (augmentation[0][:3] != original[0][:3] or augmentation[0][3] != evidence):
        return "augmentation changed the original action or derived the wrong facts"
    kind, facts, effect, extra = alternate[0]
    if kind != "Note" or effect != ["Quiet"] or extra != evidence:
        return "local computation proposed an effect or gave the wrong answer"
    if memories(facts[3][1]) != [["Did", name, evidence], *rows]:
        return "replacement lost the earlier history or recorded a different answer"
    if facts[1] != ["Turn", ["Think"]] or facts[2] != model[2] or facts[4] != ["Ready"]:
        return "wrong continuation after the local result"
    choices = [("Extend", alternate)] if not augmentation else [("Augment", augmentation), ("Replace", alternate)]
    for mode, branch in choices:
        chosen = [rule, mode]
        if gslt.evaluate("helper", model, answer, chosen) != branch[0]:
            return "reported outcome differs from execution"
        for reply in REPLIES:
            signal = ["Answer", answer[1], reply]
            if signal != answer and gslt.evaluate("helper", model, signal, chosen) != gslt.reduce("helper", model, signal):
                return "changed an unrelated answer"
    return None


def explore(depth=3):
    histories = proposals = copies = 0
    for size in range(depth + 1):
        for script in product(REPLIES, repeat=size):
            snapshot = seed(script)
            original = json.dumps(snapshot)
            histories += 1
            for trigger, tag in product(("Wants", "Says", "Invoke"), ("User", "Did", "Nagged")):
                rule = ["Rule", trigger, "recall", ["Collect", tag]]
                try:
                    error = inspect(snapshot, rule)
                except ValueError as exc:
                    error = str(exc)
                if json.dumps(snapshot) != original:
                    error = "test changed the starting agent"
                if error:
                    return dict(fault=error, script=script, rule=rule)
                proposals += 1
                copies += 2 if trigger == "Invoke" else 3
    return dict(histories=histories, proposals=proposals, copies=copies)


if __name__ == "__main__":
    result = explore()
    print(json.dumps(result))
    raise SystemExit(int("fault" in result))
