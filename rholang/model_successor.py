"""F8 on one separate copy. Follow one deliberate closure with a scripted successor."""
from pathlib import Path

from . import check_replies, last_batch, model_clients, model_resolution
from .probe import require


def initial():
    return [*model_resolution.initial(), []]


def install(run, keys, *, preferred):
    source = model_resolution.install(run, keys, preferred=preferred)
    layer = Path(__file__).with_suffix(".rho").read_text()
    reader = last_batch.reader_route(
        run, "ModelPair", '["ModelPair", step, start]', "_, _, _, _ <<- cell & @pair <<- links",
        "modelPair!(pair, step, start, height, *result)")
    route = f'            ["{run}", ["ModelResolution", step, start]] =>'
    # Only these envelopes can change the pair. Entry still serializes all
    # writers, including the existing helper Start and the delivery archive.
    helper = '                    ["helper", ["Start", _]] =>'
    linked = "".join(f'''                    [_, {pattern}] =>
                      linkStep!(actor, signal, *actual.toString(), facts, store, job, decisions, height, *result)
''' for pattern in ('["StartSuccessor", _, _, _, _, _, _, _]', '["AnswerSuccessor", _, _, _]',
                    '["AnswerModel", _, _, _, _, _, _]'))
    save = '                        ["Note", ["ModelReport", original, report]] =>'
    guard = '      [["ModelClosed", _, _, _], _] =>'
    for old, new in (
        ("outageStep, resolution, govern,", "outageStep, resolution, linkStep, links, modelPair, govern,"),
        ("  archive!([]) |", "  links!([]) |\n  archive!([]) |"),
        ("  contract entry(", layer + "\n  contract entry("),
        (route, reader + route),
        (helper, linked + helper),
        (guard, '      [["ModelSuccessor", _, _], _] => decline!(facts, store, job, *out)\n' + guard),
        (save, '''                        ["Note", ["ModelSuccessor", current, _]] =>
                          saveModel!([], facts, store, current, decisions, waiting, details,
                                     *actual.toString(), height, *updated)
''' + save),
    ):
        require(source.count(old) == 1, f"unexpected resolution controller near {old}")
        source = source.replace(old, new)
    check_replies.check(source)
    return source


def transition(state, actor, signal, deploy, *, run, height, preferred):
    """Independent transition table. The extra slot survives later delivery archives."""
    require(type(height) is int and height >= 0 and preferred in ("Either", *model_clients.CLIENTS),
            "invalid fixture")
    facts, store, job, decisions, saved, pair = state
    ignored = "Ignored", state, ["Quiet"], []
    if len(signal) == 3 and signal[0] == "ModelPair":
        if actor != "runner":
            return ignored
        view = []
        if pair:
            (assignment, _, (_, _, (_, _, question, _))), *_ = pair
            if signal[1:] == [question[2], assignment[2][1]]:
                view = [height, pair]
        return "ModelPair", state, ["Quiet"], [deploy, view]

    if signal[:1] == ["StartSuccessor"]:
        if pair or actor not in model_clients.CLIENTS or job[:1] != ["ModelClosed"]:
            return ignored
        _, (_, original, report), decision, late = job
        _, question, priority, through, (_, start, _) = original
        expected = ["StartSuccessor", facts[4][1], *question[1:], store[1], start, report[0], decision[0]]
        if (signal != expected or height < decision[1] or deploy == start
                or (priority not in ("Either", actor) and height <= through)):
            return ignored
        record = model_resolution.read(state[:5], question[2], start, height, run, preferred)
        if not record or len(record[1]) != 3:
            return ignored
        claim = [actor, deploy, height]
        successor = [*claim, signal]
        active = ["ModelSuccessor", [*original[:4], claim], signal]
        linked = [record[1], decision, late, successor, []]
        return "SuccessorStarted", [facts, store, active, decisions, saved, linked], ["Quiet"], successor

    if pair:
        attempt, decision, late, successor, result = pair
        assignment, _, (_, n, (_, previous, question, _)) = attempt
        original, start, _ = assignment[2]
        client, winner, at, command = successor
        wants = ["Wants", "open_tasks"]
        fields = [n, *question[1:], previous[1]]
        if (not late and actor == original and height >= at
                and signal == ["AnswerModel", *fields, start, wants]):
            evidence = [deploy, height, actor, signal]
            updated = [attempt, decision, evidence, successor, result]
            return "LateAnswer", [*state[:5], updated], ["Quiet"], evidence
        if signal[:1] == ["AnswerSuccessor"]:
            if (result or job[:1] != ["ModelSuccessor"] or job[1][4] != successor[:3] or job[2] != command
                    or actor != client or height < at or signal != ["AnswerSuccessor", command, winner, wants]):
                return ignored
            kind, after, effect, details = model_resolution.transition(
                [facts, store, job[1], decisions, saved], actor, ["AnswerModel", *fields, winner, wants],
                deploy, run=run, height=height, preferred=preferred)
            if kind != "Note":
                return ignored
            applied = [deploy, height, actor, signal, after[2][1], details[2]]
            return kind, [*after, [*pair[:4], applied]], effect, details

    kind, after, effect, details = model_resolution.transition(
        state[:5], actor, signal, deploy, run=run, height=height, preferred=preferred)
    if job[:1] == ["ModelSuccessor"] and kind not in (
            "Observed", "Decision", "QueryAttempt", "ModelTranscript", "ModelResolution", "Recalled"):
        return ignored
    return kind, [*after, pair], effect, details


if __name__ == "__main__":
    print(install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
