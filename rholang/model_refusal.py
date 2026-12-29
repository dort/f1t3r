"""Separate MM2 copy. End a refused turn and preserve the input for a later Ask."""
import json
from pathlib import Path

from . import check_replies, model_clients, model_encoding, model_index, model_outage, pending_query
from .model_encoding import initial
from .probe import require

DELAY = 8  # Synthetic block gap for this comparison only.


def install(run, keys, *, preferred):
    source = model_encoding.install(run, keys, preferred=preferred)
    layer = Path(__file__).with_suffix(".rho").read_text()
    layer = layer.replace("REFUSAL", json.dumps(model_outage.REFUSED)).replace("DELAY", str(DELAY))
    layer = layer.replace("KNOWN_RECIPE", model_encoding.recipe_guard())
    delivery = '                    ["helper", ["Start", _]] =>'
    for old, new in (
        ("startDelivery, govern,", "startDelivery, reportModel, readAttempt, modelStep, govern,"),
        ("  contract govern(", layer + "\n  contract modelStep("),
        ("queryAttempt!(facts, store, job, decisions, *result)",
         "readAttempt!(facts, store, job, decisions, *result)"),
        (delivery, '''                    [_, ["ReportModel", _, _, _, _, _, _]] =>
                      reportModel!(actor, signal, *actual.toString(), facts, store, job, decisions, height, *result)
''' + delivery),
    ):
        require(source.count(old) == 1, f"unexpected versioned controller near {old}")
        source = source.replace(old, new)
    check_replies.check(source)
    return source


def transition(state, actor, signal, deploy, *, run, height, preferred):
    require(type(height) is int and height >= 0 and preferred in ("Either", *model_clients.CLIENTS),
            "invalid fixture")
    facts, store, job, decisions, index, entries = state
    ignored = "Ignored", state, ["Quiet"], []

    def original(current, command):
        return model_encoding.transition(current, actor, command, deploy,
                                         run=run, height=height, preferred=preferred)

    if signal[:1] == ["ReportModel"]:
        match job:
            case ["ModelJob", ["Question", event, step] as question, priority, through,
                  [client, start, at] as claim, recipe]:
                expected = "Spaced1" if through - model_clients.WINDOW < model_encoding.SWITCH else "Compact1"
                pending = pending_query.read([facts, store, question, decisions])
                if actor != client or height < at or recipe != expected or len(pending) != 2:
                    return ignored
                base, wait = pending
                refs = [wait[1], event, step, [store[1], recipe], start]
                if signal[:-1] != ["ReportModel", *refs] or signal[-1] not in (["NoReply"], model_outage.REFUSED):
                    return ignored
                observation = signal[-1]
                attempt = [[priority, through, claim, recipe], base, wait]
                record = ["ModelReport", attempt, deploy, height]
                archive = model_index.append(index, entries, step, start, record, observation)
                pending = ["Reported", event, step, start, deploy, height, observation]
                if observation == model_outage.REFUSED:
                    facts = ["State", ["Turn", ["Rest"]], facts[2], facts[3], ["Ready"]]
                after = [facts, store, pending, decisions, *archive]
                return "ModelReported", after, ["Quiet"], [deploy, height, client, start, step, observation]
        return ignored

    if job[:1] == ["Reported"]:
        _, event, step, start, report, at, observation = job
        if signal == ["QueryAttempt"] and actor in ("runner", *model_clients.CLIENTS):
            entry = model_index.lookup(index, entries, [step, start])
            return "QueryAttempt", state, ["Quiet"], [deploy, height, [job, entry]]
        if (actor == "agent" and signal == ["ResumeModel", event, step, start, report]
                and observation == model_outage.REFUSED and height >= at + DELAY
                and facts[1] == ["Turn", ["Rest"]] and facts[4] == ["Ready"]):
            awake = ["State", ["Turn", ["Think"]], *facts[2:]]
            return original([awake, store, ["Request", event], decisions, index, entries], ["Step"])
        # Inspection and recall of an earlier tool decision remain available.
        if not (signal in (["Refresh"], ["Inspect"]) or
                len(signal) == 2 and signal[0] in ("Decision", "ModelTranscript", "ModelHistory") or
                actor == "owner" and len(signal) == 4 and signal[0] == "Decide"
                and isinstance(signal[1], str) and signal[1] in decisions):
            return ignored
    return original(state, signal)


if __name__ == "__main__":
    print(install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
