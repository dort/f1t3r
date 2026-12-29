"""F5. Recover an idle MM2 repair with the reports that survived at adoption."""
from copy import deepcopy
from pathlib import Path
from textwrap import dedent, indent

from . import idle_package, last_batch, task_package
from .probe import require


def initial():
    return [*task_package.initial(), []]  # cell and a separate publication archive


def install(run, keys):
    source = task_package.install(run, keys)
    layer = Path(__file__).with_suffix(".rho").read_text()
    body = Path(idle_package.__file__).with_suffix(".rho").read_text()
    require(layer.count("IDLE_READ") == 1, "unexpected idle reader")
    layer = layer.replace("IDLE_READ", indent(dedent(body), " " * 6).strip())
    reader = last_batch.reader_route(
        run, "PublishedPackage", '["PublishedPackage"]',
        "@facts, @store, @job, @decisions <<- cell & @saved <<- archive",
        "readPublication!(facts, store, job, decisions, saved, *result)")
    route = f'            ["{run}", ["Inspect"]] =>'
    # Preserve the existing decision write. Hold the cell until the old
    # archive entry has been taken, without passing the whole log or rows.
    _, write, rest = source.partition("updated!(decisions.set(")
    body, end, _ = rest.partition("} else { updated!(decisions) }")
    require(write and end, "unexpected decision write")
    decision = write + body.rstrip()
    save = """new retained in {
                        savePublication!(kind, job, store.nth(0), store.nth(2), signal.nth(3),
                                         *actual.toString(), *retained) |
                        for (_ <- retained) {
                          DECISION
                        }
                      }""".replace("DECISION", decision)
    for old, new in (
        ("lessonStep, govern,", "lessonStep, archive, savePublication, readPublication, govern,"),
        ("  cell!([", "  archive!([]) |\n  cell!(["),
        ("  contract entry(", layer + "\n  contract entry("),
        (route, reader + route),
        (decision, save),
    ):
        require(source.count(old) == 1, "unexpected publication route")
        source = source.replace(old, new)
    return source


def read(live, saved):
    record = idle_package.read(live)
    if not record or record == ["Incomplete"]:
        return record
    match saved:
        case [published, reports] if published == record[1:]:
            return [record, reports]
    return ["Incomplete"]


def transition(state, actor, signal, deploy, *, run):
    *live, saved = state
    if signal == ["PublishedPackage"]:
        if actor != "runner":
            return "Ignored", state, ["Quiet"], []
        return "PublishedPackage", state, ["Quiet"], [deploy, read(live, saved)]

    kind, after, effect, details = task_package.transition(live, actor, signal, deploy, run=run)
    if kind == "Adopted" and live[2][:1] == ["Publication"]:
        _, store, (_, base, comparison, reports), _ = live
        scope = [base, *comparison[1:3]]
        pair = [store[0] + 1, deploy, signal[3], scope, comparison[4], store[2]]
        # Fault injection can change the live copy independently.
        saved = deepcopy([pair, reports])
    return kind, [*after, saved], effect, details


if __name__ == "__main__":
    print(install("0" * 32, task_package.KEYS), end="")
