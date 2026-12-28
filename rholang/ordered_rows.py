"""An isolated Open checker. Compare its saved lessons with the installed serial order."""
import json
from pathlib import Path

from . import gslt, last_batch, learn, mm2
from .deferred_batch import contract
from .deploy import digest
from .probe import require
from .protocol import run_id

TABLE = {row[0]: row for row in learn.CASES}
VERSION = digest(json.dumps(learn.CASES, separators=(",", ":")))


def scope(run):
    return [run_id(run), "genesis", "Open", VERSION, "FirstMismatch", list(TABLE)]


def install(run, keys):
    """Reuse the private MM2 interpreter and the serial checker on singleton rows."""
    return render(run, keys, Path(__file__).with_suffix(".rho").read_text(), "", "RowBook")


def render(run, keys, body, extra_names, reader):
    """Share the same installed rows and authenticated single-cell peek."""
    require(list(TABLE) == list("abcdefgh"), "the fixture requires the eight ordered rows")
    checks = contract("learn.rho", "derive") + contract("learn.rho", "checkRows")
    for name, data in (("ROW_SCOPE", scope(run)), ("ROW_ORDER", list(TABLE)), ("ROW_TABLE", TABLE)):
        body = body.replace(name, json.dumps(data))
    names = "derive, checkRows, openDraft, evaluateRow, collectRows, lesson"
    source = gslt.kernel(run, keys, names + extra_names, checks + body, runner=True)
    route = f'            ["{run}", signal] =>'
    require(source.count(route) == 1, "unexpected kernel entry")
    peek = last_batch.reader_route(run, reader, json.dumps([reader]), "_, _, @progress <<- cell", "result!(progress)")
    return source.replace(route, peek + route)


def verdict(program, key):
    _, status, due, want, _ = TABLE[key]
    got = "Yes" if ("Open", "Yes") in mm2.derive(program, status, due) else "No"
    return ["Agreed"] if want == got else ["Witness", key, status, due, want, got]


def valid_entry(key, entry):
    """Check the private evaluator's result shape without running the draft again."""
    match entry:
        case [str() as source, ["Agreed"]]:
            return bool(source)
        case [str() as source, ["Witness", row, str(), str(), str(), str()]]:
            return bool(source) and row == key
    return False


def lesson(book, writer, *, order=TABLE):
    for key in order:
        if key not in book:
            return ["Resume", key]
        if book[key][1][0] == "Witness":
            return ["Teach", key, writer]
    return ["Covered", writer]


def transition(progress, actor, signal, deploy, *, run):
    """The isolated cell keeps the initial GSLT facts and has no active rules."""
    kind, after, details = "Ignored", progress, []
    if signal == ["RowBook"]:
        if actor == "runner":
            kind, details = "RowBook", [deploy, progress]
        return after, dict(run=run, kind=kind, effect=["Quiet"], details=details)
    match actor, signal, progress:
        case "agent", ["Begin", "genesis", "Open", program], [] if learn.legal(program, "Open"):
            kind, after = "Begun", [deploy, scope(run), program, {}, ["Resume", "a"]]
        case ("runner", ["CheckRows", ref, list() as keys],
              [ticket, binding, program, book, ["Resume", _]]) if ref == ticket and binding == scope(run):
            if (1 <= len(keys) <= 2 and all(isinstance(k, str) and k in TABLE and k not in book for k in keys)
                    and len(set(keys)) == len(keys)):
                updated = {**book, **{k: [deploy, verdict(program, k)] for k in keys}}
                kind, details = "Checked", lesson(updated, deploy)
                after = [ticket, binding, program, updated, details]
        case "owner", ["RetireTest", ref], [ticket, _, _, _, _] if ref == ticket:
            kind, after, details = "Retired", [], [ticket]
    return after, dict(run=run, kind=kind, effect=["Quiet"], state=[gslt.initial(), [], after], details=details)


if __name__ == "__main__":
    from .evidence import KEYS
    print(install("0" * 32, KEYS), end="")
