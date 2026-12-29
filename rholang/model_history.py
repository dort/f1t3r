"""A private history of displaced ModelBody entries. Only a repaired Note extends it."""
from pathlib import Path

from . import check_replies, last_batch, model_body, model_clients
from .probe import require


def initial():
    return [*model_body.initial(), [[], {}]]


def install(run, keys, *, preferred):
    source = model_body.install(run, keys, preferred=preferred)
    layer = Path(__file__).with_suffix(".rho").read_text()
    reader = last_batch.reader_route(
        run, "ModelHistory", '["ModelHistory", target]',
        "@saved <<- archive & @past <<- priorNotes",
        "readHistory!(saved, past, target, height, *result)")
    route = f'            ["{run}", ["ModelTranscript", step]] =>'
    # The existing delivery Start still takes only the latest record.
    for old, new in (
        ("archive, saveModel,", "archive, priorNotes, retainModel, readHistory, saveModel,"),
        ("  archive!([]) |", "  priorNotes!([[], {}]) |\n  archive!([]) |"),
        ("  contract saveModel(", layer + "\n  contract saveModel("),
        ("for (@record <- checked; _ <- archive)", "for (@record <- checked)"),
        ("archive!([job.nth(1).nth(2), record, [], body]) | out!(decisions)",
         "retainModel!([job.nth(1).nth(2), record, [], body], decisions, *out)"),
        (route, reader + route),
    ):
        require(source.count(old) == 1, f"unexpected body installation near {old}")
        source = source.replace(old, new)
    check_replies.check(source)
    return source


def key(saved):
    step, _, _, body = saved
    return [step, body[3]]


def transition(state, actor, signal, deploy, *, run, height, preferred):
    *live, past = state
    saved = live[4]
    previous, book = past
    if len(signal) == 2 and signal[0] == "ModelHistory":
        if actor != "runner":
            return "Ignored", state, ["Quiet"], []
        target = signal[1]
        view = []
        if target == [] and saved:
            view = [height, target, previous, saved]
        elif isinstance(target, list) and len(target) == 2 and isinstance(target[0], str):
            link, record = book.get(target[0], (previous, saved))
            if record and key(record) == target:
                view = [height, target, link, record]
        return "ModelHistory", state, ["Quiet"], [deploy, view]

    kind, after, effect, details = model_body.transition(
        live, actor, signal, deploy, run=run, height=height, preferred=preferred)
    if kind == "Note" and live[2][:1] == ["ModelJob"] and saved:
        past = [key(saved), {**book, saved[0]: [previous, saved]}]
    return kind, [*after, past], effect, details


if __name__ == "__main__":
    print(install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
