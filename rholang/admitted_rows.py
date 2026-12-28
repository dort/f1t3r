"""Separate settled admission from private Open evaluation. No retry or dispatch."""
from pathlib import Path

from . import gslt, ordered_rows
from .deferred_batch import contract
from .probe import require


def install(run, keys):
    shared = ("openDraft", "evaluateRow", "collectRows", "lesson")
    body = "".join(contract("ordered_rows.rho", name) for name in shared)
    body += Path(__file__).with_suffix(".rho").read_text()
    names = ", reserveRows, prepareRows, stage, mergeRows"
    source = ordered_rows.render(run, keys, body, names, "RowAdmissions")
    # Only this installation waits for the copy before taking the cell.
    take = "for (@actor <- role; @facts, @active, @pending <- cell)"
    call = "govern!(actor, signal, *actual.toString(), facts, active, pending, *updated)"
    require(source.count(take) == source.count(call) == 1, "unexpected GSLT entry")
    return source.replace(take, "for (@actor <- role)").replace(
        call, "stage!(actor, signal, *actual.toString(), *updated)")


def transition(progress, actor, signal, deploy, *, run):
    """Claims persist beside the original book until retirement, including after Teach."""
    kind, after, details = "Ignored", progress, []
    if signal == ["RowAdmissions"]:
        if actor == "runner":
            kind, details = "RowAdmissions", [deploy, progress]
        return after, dict(run=run, kind=kind, effect=["Quiet"], details=details)

    match actor, signal, progress:
        case "agent", ["Begin", _, _, _], []:
            core, reply = ordered_rows.transition([], actor, signal, deploy, run=run)
            if reply["kind"] == "Begun":
                kind, after = "Begun", [core, {}]
        case ("runner", ["AdmitRows", ref, list() as keys],
              [[ticket, binding, _, _, ["Resume", _]] as core, claims]) if ref == ticket:
            if (binding == ordered_rows.scope(run) and 1 <= len(keys) <= 2
                    and all(isinstance(k, str) and k in ordered_rows.TABLE and k not in claims for k in keys)
                    and len(set(keys)) == len(keys)):
                kind, details = "Admitted", [ticket, deploy, keys]
                after = [core, {**claims, **{k: [deploy, keys] for k in keys}}]
        case ("runner", ["FinishRows", ref, admission, str() as first],
              [[ticket, _, _, _, ["Resume", _]] as core, claims]) if ref == ticket and first in claims:
            writer, keys = claims[first]
            if admission == writer and first == keys[0]:
                checked, reply = ordered_rows.transition(core, actor, ["CheckRows", ref, keys], deploy, run=run)
                kind, after, details = reply["kind"], [checked, claims], reply["details"]
        case "owner", ["RetireTest", ref], [[ticket, _, _, _, _], _] if ref == ticket:
            kind, after, details = "Retired", [], [ticket]

    return after, dict(run=run, kind=kind, effect=["Quiet"], state=[gslt.initial(), [], after], details=details)


if __name__ == "__main__":
    from .evidence import KEYS
    print(install("0" * 32, KEYS), end="")
