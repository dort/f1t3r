"""F2. Require two reports of the same MM2 repair and rollback tool on a separate copy."""
from pathlib import Path
import re

from . import evidence, task_decision, task_restore
from .probe import require
from .task_decision import initial


WORKERS = ("one", "two", "three")
KEYS = {**evidence.KEYS, **{name: "04" + str(i) * 128 for i, name in enumerate(WORKERS, 5)}}


def install(run, keys):
    require(set(keys) == set(KEYS) and len(set(keys.values())) == len(KEYS)
            and all(re.fullmatch(r"04[a-f0-9]{128}", key) for key in keys.values()),
            "need seven distinct test public keys")
    source = task_decision.install(run, {role: keys[role] for role in evidence.KEYS})
    roles = "".join(f'\n            "{keys[name]}" => role!("{name}")' for name in WORKERS)
    layer = Path(__file__).with_suffix(".rho").read_text()
    for old, new in (
        ('=> role!("runner")', '=> role!("runner")' + roles),
        ("bufferStep, govern,", "bufferStep, lessonStep, govern,"),
        ("contract govern(", "contract lessonStep("),
        ("  contract entry(", layer + "\n  contract entry("),
    ):
        require(source.count(old) == 1, "unexpected task decision controller")
        source = source.replace(old, new)
    return source


def govern(state, actor, signal, deploy, *, run):
    facts, store, job = state
    ignored = "Ignored", state, ["Quiet"], []
    if job[:1] == ["Publication"]:
        _, base, comparison, reports = job
        if actor in WORKERS:
            status, writer = reports[actor]
            refs = [base, *comparison[1:3], writer]
            expected = (["Missing", *refs] if status == "Ready"
                        else ["Ready", *refs, comparison[4], store[2]])
            if base != store[1] or signal != expected:
                return ignored
            updated = {**reports, actor: [signal[0], deploy]}
            return ("Reported", [facts, store, [*job[:3], updated]], ["Quiet"],
                    [actor, signal[0], deploy, refs])
        if actor == "owner" and len(signal) == 4 and signal[0] == "Decide":
            copies = sum(reports[name][0] == "Ready" for name in WORKERS)
            if base != store[1] or (signal[3] != "Keep" and copies < 2):
                return ignored
            decision = task_restore.transition([facts, store, comparison], actor, signal, deploy, run=run)
            return decision if decision[0] in ("Adopted", "Kept") else ignored

    kind, after, effect, details = task_restore.transition(state, actor, signal, deploy, run=run)
    if kind == "Pause" and job[:1] == ["Compared"] and store[2]:
        reports = {name: ["Unknown", []] for name in WORKERS}
        after = [after[0], store, ["Publication", store[1], job, reports]]
    return kind, after, effect, details


def transition(state, actor, signal, deploy, *, run):
    return task_decision.transition(state, actor, signal, deploy, run=run, govern=govern)


if __name__ == "__main__":
    print(install("0" * 32, KEYS), end="")
