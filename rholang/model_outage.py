"""Keep a winning client's observation beside the claim on a separate MM2 copy."""
import json
from pathlib import Path

from . import check_replies, model_clients, model_transcript
from .model_transcript import initial
from .probe import require

REFUSAL = {"error": "insufficient credit"}
REFUSED = ["HTTP", "402", json.dumps(REFUSAL).encode().hex()]


def install(run, keys, *, preferred):
    source = model_transcript.install(run, keys, preferred=preferred)
    layer = Path(__file__).with_suffix(".rho").read_text().replace("REFUSAL_HEX", REFUSED[2])
    # The same QueryAttempt peek still checks the repair and frozen context.
    # A fourth assignment field prevents a live client from treating a
    # reported claim as the fresh three-field confirmation of its Start.
    unpack = "        _ => unpack!(pending, [])"
    for old, new in (
        ("startDelivery, govern,", "startDelivery, modelStep, govern,"),
        ("  contract govern(", layer + "\n  contract modelStep("),
        (unpack, """        ["ModelReport", ["ModelJob", question, preferred, through, claim], report] =>
          unpack!(question, [preferred, through, claim, report])
""" + unpack),
    ):
        require(source.count(old) == 1, "unexpected model transcript")
        source = source.replace(old, new)
    check_replies.check(source)
    return source


def transition(state, actor, signal, deploy, *, run, height, preferred):
    require(type(height) is int and height >= 0 and preferred in ("Either", *model_clients.CLIENTS),
            "invalid fixture")
    facts, store, job, decisions, saved = state
    ignored = "Ignored", state, ["Quiet"], []
    if job[:1] == ["ModelReport"]:
        if signal == ["QueryAttempt"]:
            _, original, report = job
            kind, _, effect, details = model_clients.transition(
                [facts, store, original, decisions], actor, signal, deploy,
                run=run, height=height, preferred=preferred)
            if kind == "QueryAttempt" and len(details[2]) == 3:
                assignment, base, wait = details[2]
                details = [deploy, height, [[*assignment, report], base, wait]]
            return kind, state, effect, details
        # Preserve the existing read routes and recall of earlier decisions.
        recall = (actor == "owner" and len(signal) == 4 and signal[0] == "Decide"
                  and isinstance(signal[1], str) and signal[1] in decisions)
        if not (recall or signal in (["Inspect"], ["Refresh"])
                or len(signal) == 2 and signal[0] in ("Decision", "ModelTranscript")):
            return ignored
    if signal[:1] == ["ReportModel"]:
        match job, facts[4]:
            case ["ModelJob", ["Question", event, step], _, _, [client, start, at]], ["Model", number]:
                expected = ["ReportModel", number, event, step, store[1], start]
                if (actor == client and height >= at and signal[:-1] == expected
                        and signal[-1] in (["NoReply"], REFUSED)):
                    report = [deploy, height, signal[-1]]
                    after = [facts, store, ["ModelReport", job, report], decisions, saved]
                    return "ModelReported", after, ["Quiet"], [deploy, height, client, start, step, signal[-1]]
        return ignored
    return model_transcript.transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)


if __name__ == "__main__":
    print(install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
