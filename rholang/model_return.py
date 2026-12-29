"""Read one repaired model claim on either side of Note. No new writer route."""
from pathlib import Path

from . import check_replies, last_batch, model_clients, model_transcript, pending_query
from .model_transcript import initial
from .probe import require


def install(run, keys, *, preferred):
    source = model_transcript.install(run, keys, preferred=preferred)
    layer = Path(__file__).with_suffix(".rho").read_text()
    reader = last_batch.reader_route(
        run, "ModelReturn", '["ModelReturn", step, start]',
        "@facts, @store, @job, @decisions <<- cell & @saved <<- archive",
        "modelReturn!(facts, store, job, decisions, saved, step, start, height, *result)")
    route = f'            ["{run}", ["ModelTranscript", step]] =>'
    for old, new in (
        ("archive, saveModel,", "archive, modelReturn, saveModel,"),
        ("  contract entry(", layer + "\n  contract entry("),
        (route, reader + route),
    ):
        require(source.count(old) == 1, "unexpected transcript installation")
        source = source.replace(old, new)
    check_replies.check(source)
    return source


def read(state, step, start, height):
    facts, store, job, decisions, saved = state
    match saved:
        case [ref, record, delivery] if step == ref:
            match record:
                case ["ModelNote", [_, _, [_, writer, _]], _, _, _, _, _] if writer == start:
                    return ["Applied", height, record, delivery]
            return []
        case [] | [_, _, _]:
            pass
        case _:
            return []
    match job:
        case ["ModelJob", ["Question", _, ask] as question, _, _, [_, winner, _]] if (ask, winner) == (step, start):
            view = pending_query.read([facts, store, question, decisions])
            if len(view) == 2:
                return ["Pending", height, [job[2:], *view]]
    return []


def transition(state, actor, signal, deploy, *, run, height, preferred):
    if len(signal) == 3 and signal[0] == "ModelReturn":
        if actor != "runner":
            return "Ignored", state, ["Quiet"], []
        return "ModelReturn", state, ["Quiet"], [deploy, read(state, *signal[1:], height)]
    return model_transcript.transition(state, actor, signal, deploy, run=run, height=height, preferred=preferred)


if __name__ == "__main__":
    print(install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
