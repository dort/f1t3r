"""Stage 4 fixture. Only a model answer can introduce a task selector."""
import json
from pathlib import Path

from . import gslt, learn, mm2
from .probe import require


def initial():
    # Revision, last activation or rollback, current manifest, fallback, rows.
    return [gslt.initial(), [0, "genesis", [], [], [["A", "open"], ["B", "done"]]], []]


def install(run, keys, *, delivery=False, confirmation=False, buffering=False, correction=False,
            race=False, batch=False):
    """Use the existing six rules and the same private MM2 evaluator as Learn."""
    derive, marker, _ = learn.contracts().partition("  contract valid(")
    require(marker and derive.count("contract ") == 1, "unexpected MM2 evaluator")
    contracts = derive + Path(__file__).with_suffix(".rho").read_text()
    names = ("derive, syntax, selectIds, examine, invokeTask, expectedIds, "
             "trial, compare, finishCheck, hear, decline")
    # Each separate installation wraps the preceding controller. Preserve
    # the original renderings for replay.
    require(not (race and batch), "separate task installations")
    correction = correction or race or batch
    buffering = buffering or correction
    confirmation = confirmation or buffering
    for enabled, inner, layer in ((delivery or confirmation, "taskStep", "task_send.rho"),
                                  (confirmation, "sendStep", "task_confirm.rho"),
                                  (buffering, "confirmStep", "task_buffer.rho"),
                                  (correction, "bufferStep", "task_correction.rho"),
                                  (race, "correctionStep", "task_race.rho"),
                                  (batch, "correctionStep", "task_batch.rho")):
        if not enabled:
            continue
        require(contracts.count("contract govern(") == 1, "unexpected task entry")
        names += ", " + inner
        contracts = contracts.replace("contract govern(", f"contract {inner}(")
        contracts += Path(__file__).with_name(layer).read_text()
    source = gslt.kernel(run, keys, names, contracts, runner=True)
    before = f"cell!({json.dumps(gslt.initial())}, [], [])"
    after = "cell!(" + ", ".join(map(json.dumps, initial())) + ")"
    # One coherent observation while the worker is absent. Never take the cell for a read.
    route = f'["{run}", signal] =>'
    require(source.count(before) == source.count(route) == 1, "unexpected kernel route")
    read = f'''["{run}", ["Inspect"]] => {{
              for (@actor <- role) {{ for (@facts, @active, @pending <<- cell) {{
                if (actor == "runner") {{
                  reply!({{"run": "{run}", "kind": "Observed", "state": [facts, active, pending],
                          "effect": ["Quiet"], "details": [*actual.toString()]}})
                }} else {{
                  reply!({{"run": "{run}", "kind": "Ignored", "state": [facts, active, pending],
                          "effect": ["Quiet"], "details": []}})
                }}
              }} }}
            }}
            '''
    return source.replace(before, after).replace(route, read + route)


def legal(program):
    if not isinstance(program, list) or not 1 <= len(program) <= 3:
        return False
    allowed = [["Include", [["Status", s]]] for s in ("open", "done", "waiting")]
    return all(c in allowed and program.count(c) == 1 for c in program)


def select(program, rows):
    return ["Ids", [key for key, status in rows if ("Include", "Yes") in mm2.derive(program, status, "NA")]]


def examine(program, current, rows):
    """Each instruction tests just one status. The empty list contributes nothing."""
    for status in ("open", "done", "waiting"):
        want = "Yes" if status == "open" or (current and status == "waiting") else "No"
        got = "Yes" if select(program, [["sample", status]])[1] else "No"
        if got != want:
            return ["Witness", status, want, got]
    proposed = select(program, rows)
    if not current:
        return [["Keep", ["Absent"], []], ["Extend", proposed, []]]
    old = select(current[-1][-1], rows)
    return [["Keep", old, []], ["Augment", old, proposed], ["Replace", proposed, []]]


def transition(state, actor, signal, deploy):
    facts, store, job = state
    revision, base, current, fallback, rows = store
    rest = facts[1] == ["Turn", ["Rest"]]
    waiting = facts[4]
    quiet = ["Quiet"]
    ignored = "Ignored", state, quiet, []
    if actor == "runner" and signal == ["Inspect"]:
        return "Observed", state, quiet, [deploy]
    if rest:
        if actor == "agent" and len(signal) == 4 and signal[:3] == ["Event", facts[2][1], base]:
            event = signal[3]
            if event == "include-waiting" and current and not fallback:
                if len(rows) == 2:
                    store = [*store[:4], rows + [["C", "waiting"]]]
            elif event != "query" and not (event == "create" and not current):
                return ignored
            _, after, _, _ = gslt.reduce(actor, facts, ["Event", event])
            return "Hear", [after, store, [] if event == "query" else ["Lesson", []]], quiet, []
        if actor == "agent" and signal == ["AddD", base] and fallback and len(rows) == 3 and not job:
            return "Added", [facts, [*store[:4], rows + [["D", "open"]]], []], quiet, []
        if actor == "owner" and signal == ["Rollback", base] and fallback:
            restored = [revision + 1, deploy, fallback, [], rows]
            return "Restored", [facts, restored, []], quiet, [base]
        if actor == "owner" and job and job[0] == "Compared":
            _, ticket, check, parent, draft, report = job
            if len(signal) == 4 and signal[:3] == ["Decide", ticket, check]:
                mode = signal[3]
                if mode == "Keep":
                    return "Kept", [facts, store, []], quiet, []
                if mode in [case[0] for case in report]:
                    manifest = [ticket, check, deploy, mode, draft]
                    return "Adopted", [facts, [revision + 1, deploy, manifest, current, rows], []], quiet, manifest
        return ignored
    if actor == "agent" and signal == ["Step"] and facts[1] == ["Turn", ["Think"]]:
        _, after, (_, n, history), _ = gslt.reduce(actor, facts, signal)
        return "Ask", [after, store, job], ["AskModel", n, ["Context", store, job, history]], []

    if (actor == "runner" and job[:1] == ["Testing"] and signal == ["Check", job[1]]
            and waiting[0] == "Tool" and waiting[2] == "propose"):
        _, ticket, parent, draft = job
        report = examine(draft[-1], current, rows)
        verdict = "Revise" if report[0] == "Witness" else "Compared"
        result = [verdict, ticket, deploy, parent, draft, report]
        _, after, _, _ = gslt.reduce("helper", facts, ["Result", waiting[1], "propose", result])
        progress = ["Lesson", ticket] if verdict == "Revise" else result
        return verdict, [after, store, progress], quiet, result

    if actor != "helper" or waiting[0] != "Model" or len(signal) != 3 or signal[:2] != ["Answer", waiting[1]]:
        return ignored
    n, reply = waiting[1], signal[2]
    if reply == ["Rests"]:
        _, after, _, _ = gslt.reduce(actor, facts, signal)
        return "Pause", [after, store, job if job[:1] == ["Compared"] else []], quiet, []
    if job[:1] == ["Lesson"] and isinstance(reply, list) and len(reply) == 4 and reply[:3] == ["Define", base, job[1]]:
        draft = reply[3]
        if (isinstance(draft, list) and len(draft) == 4 and draft[:3] == ["open_tasks", "NoArgs", "Ids"]
                and legal(draft[3])):
            _, after, _, _ = gslt.reduce(actor, facts, ["Answer", n, ["Wants", "propose"]])
            return "Proposed", [after, store, ["Testing", deploy, job[1], draft]], quiet, [deploy]
    if reply == ["Wants", "open_tasks"] and current and not job:
        _, tool, _, _ = gslt.reduce(actor, facts, signal)
        shadow = current[3] == "Augment"
        selected = fallback if shadow else current
        value = select(selected[-1][-1], rows)
        prediction = select(current[-1][-1], rows) if shadow else []
        _, after, _, _ = gslt.reduce(actor, tool, ["Result", n, "open_tasks", value])
        return "Note", [after, store, []], quiet, [base, value, prediction]
    return ignored


if __name__ == "__main__":
    from .evidence import KEYS
    print(install("0" * 32, KEYS), end="")
