"""Compare private, immutable repaired Notes with the moving history map."""
from pathlib import Path

from . import check_replies, last_batch, model_body, model_clients
from .probe import require


def initial():
    return [*model_clients.initial(), [[], {}], {}]


def install(run, keys, *, preferred):
    source = model_body.install(run, keys, preferred=preferred)
    layer = Path(__file__).with_suffix(".rho").read_text()
    # Keep the two receipt formats. Transcript is still limited to the head.
    def reader(kind, field, target, project):
        return last_batch.reader_route(
            run, kind, f'["{kind}", {field}]', "@index <<- archive",
            """new loaded in {
                        lookupNote!(index, TARGET, *loaded) |
                        for (@entry <- loaded) {
                          match entry {
                            [previous, [ref, record, delivery, body]] => PROJECT
                            _ => result!([])
                          }
                        }
                      }""".replace("TARGET", target).replace("PROJECT", project))

    history = reader("ModelHistory", "target", "target",
                     "result!([height, target, previous, entry.nth(1)])")
    transcript = reader("ModelTranscript", "step", "[]",
                        "{ if (ref == step) { result!([height, record, delivery, body]) } else { result!([]) } }")
    start = source.index("  // Only the helper Start route")
    end = source.index("  contract entry(", start)
    source = source[:start] + layer + source[end:]
    start = source.index(f'            ["{run}", ["ModelTranscript", step]] =>')
    end = source.index(f'            ["{run}", ["QueryAttempt"]] =>', start)
    source = source[:start] + history + transcript + source[end:]
    for old, new in (
        ("archive, saveModel,", "archive, notes, writeNote, peekNote, lookupNote, saveModel,"),
        ("  archive!([]) |", "  archive!([[], {}]) |"),
        ("for (@record <- checked; _ <- archive)", "for (@record <- checked)"),
        ("archive!([job.nth(1).nth(2), record, [], body]) | out!(decisions)",
         "writeNote!([job.nth(1).nth(2), body.nth(3)], record, body, decisions, *out)"),
    ):
        require(source.count(old) == 1, f"unexpected body installation near {old}")
        source = source.replace(old, new)
    check_replies.check(source)
    return source


def lookup(index, entries, target):
    head, by_step = index
    pair = head if target == [] else target
    match pair:
        case [str(step), str(start)] if step in by_step and by_step[step][0] == start:
            previous, record, body = entries[step, start]
            return [previous, [step, record, by_step[step][1], body]]
    return []


def append(index, entries, step, start, record, body):
    """Allocate one immutable entry with a link to the previous head."""
    head, by_step = index
    require(step not in by_step, "reused Step deploy ID")
    return ([[step, start], {**by_step, step: [start, []]}],
            {**entries, (step, start): [head, record, body]})


def transition(state, actor, signal, deploy, *, run, height, preferred):
    *live, index, entries = state
    if len(signal) == 2 and signal[0] == "ModelHistory":
        if actor != "runner":
            return "Ignored", state, ["Quiet"], []
        found = lookup(index, entries, signal[1])
        view = [height, signal[1], *found] if found else []
        return "ModelHistory", state, ["Quiet"], [deploy, view]

    # Project the current entry for the original Note and delivery checks.
    current = lookup(index, entries, [])
    saved = current[1] if current else []
    kind, after, effect, details = model_body.transition(
        [*live, saved], actor, signal, deploy, run=run, height=height, preferred=preferred)
    head, by_step = index
    if kind == "Note" and live[2][:1] == ["ModelJob"]:
        step, record, _, body = after[4]
        start = body[3]
        index, entries = append(index, entries, step, start, record, body)
    elif kind == "Started" and live[1][3]:
        step, start = head
        index = [head, {**by_step, step: [start, after[4][2]]}]
    return kind, [*after[:4], index, entries], effect, details


if __name__ == "__main__":
    print(install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
