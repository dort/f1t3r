"""On a separate copy, settle a reported MM2 attempt against an owner supersede."""
from pathlib import Path

from . import check_replies, last_batch, model_clients, model_outage
from .model_outage import initial
from .probe import require


def install(run, keys, *, preferred):
    source = model_outage.install(run, keys, preferred=preferred)
    layer = Path(__file__).with_suffix(".rho").read_text()
    reader = last_batch.reader_route(
        run, "ModelResolution", '["ModelResolution", step, start]',
        "@facts, @store, @job, @decisions <<- cell & @saved <<- archive",
        "resolution!(facts, store, job, decisions, saved, step, start, height, *result)")
    route = f'            ["{run}", ["ModelTranscript", step]] =>'
    # Give the last Note a fourth field for a prior report. Carry it
    # through the helper's Start without changing the delivery interface.
    for old, new in (
        ("modelStep, govern,", "modelStep, outageStep, resolution, govern,"),
        ("  contract govern(", layer + "\n  contract outageStep("),
        (route, reader + route),
        ("[ref, record, delivery] =>", "[ref, record, delivery, _] =>"),
        ("_, noted], []] =>", "_, noted], [], report] =>"),
        ('["helper", identity, height]])', '["helper", identity, height], report])'),
        ("contract saveModel(@facts,", "contract saveModel(@report, @facts,"),
        ("record, []]) | out!(decisions)", "record, [], report]) | out!(decisions)"),
        ("saveModel!(facts, store, job,", "saveModel!([], facts, store, job,"),
        ('                        ["Note", ["ModelJob",', '''                        ["Note", ["ModelReport", original, report]] =>
                          saveModel!(report, facts, store, original, decisions, waiting, details,
                                     *actual.toString(), height, *updated)
                        ["Note", ["ModelJob",'''),
    ):
        require(source.count(old) == 1, f"unexpected outage controller near {old}")
        source = source.replace(old, new)
    check_replies.check(source)
    return source


def read(state, step, start, height, run, preferred):
    facts, store, job, decisions, saved = state
    match saved:
        case [ref, ["ModelNote", [_, _, [_, writer, _]] as assignment, base, context,
                    ["send.0", _, _, _, n, _, _, _] as offer, prediction, noted],
              delivery, [_, _, ["NoReply"]] as report] if (ref, writer) == (step, start):
            attempt = [[*assignment, report], base, ["AwaitAnswer", n, context]]
            return [height, attempt, ["Applied", offer, prediction, noted, delivery]]
    outcome = ["Held"]
    if job[:1] == ["ModelClosed"]:
        _, job, decision, late = job
        outcome = ["Superseded", decision, late]
    match job:
        case ["ModelReport", ["ModelJob", ["Question", _, ask], _, _, [_, winner, _]], [_, _, ["NoReply"]]]:
            if (ask, winner) != (step, start):
                return []
            _, _, _, details = model_outage.transition(
                [facts, store, job, decisions, saved[:3]], "runner", ["QueryAttempt"], "peek",
                run=run, height=height, preferred=preferred)
            return [height, details[2], outcome]
    return []


def transition(state, actor, signal, deploy, *, run, height, preferred):
    require(type(height) is int and height >= 0 and preferred in ("Either", *model_clients.CLIENTS),
            "invalid fixture")
    facts, store, job, decisions, saved = state
    ignored = "Ignored", state, ["Quiet"], []
    if len(signal) == 3 and signal[0] == "ModelResolution":
        if actor != "runner":
            return ignored
        view = read(state, *signal[1:], height, run, preferred)
        return "ModelResolution", state, ["Quiet"], [deploy, view]

    def original(current):
        return model_outage.transition([facts, store, current, decisions, saved[:3]], actor, signal, deploy,
                                       run=run, height=height, preferred=preferred)

    # The inherited peeks and recall of a prior tool decision never
    # advance a closed job. All other commands need the current attempt.
    closed = job[:1] == ["ModelClosed"]
    pending = job[1] if closed else job
    match pending, facts[4]:
        case (["ModelReport", ["ModelJob", question, _, _, [client, start, _]], [writer, at, ["NoReply"]] as report],
              ["Model", n]):
            refs = [n, *question[1:], store[1], start]
            if actor == "owner" and signal == ["SupersedeModel", *refs, writer, "owner"]:
                if closed or height < at:
                    return ignored
                decision = [deploy, height, signal]
                after = [facts, store, ["ModelClosed", job, decision, []], decisions, saved]
                return "Superseded", after, ["Quiet"], decision
            if actor == client and signal == ["AnswerModel", *refs, ["Wants", "open_tasks"]]:
                if closed:
                    if job[3] or height < job[2][1]:
                        return ignored
                    late = [deploy, height, actor, signal]
                    after = [facts, store, [*job[:3], late], decisions, saved]
                    return "LateAnswer", after, ["Quiet"], late
                if height < at:
                    return ignored
                kind, after, effect, details = original(pending[1])
                if kind != "Note":
                    return ignored
                return kind, [*after[:4], [*after[4], report]], effect, details

    kind, after, effect, details = original(job)
    if closed and kind not in ("Observed", "Decision", "QueryAttempt", "ModelTranscript", "Recalled"):
        return ignored
    if after[4]:
        report = [] if kind == "Note" and job[:1] == ["ModelJob"] else saved[3]
        after[4] = [*after[4], report]
    return kind, after, effect, details


if __name__ == "__main__":
    print(install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
