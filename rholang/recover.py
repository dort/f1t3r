"""MM2 with controller-owned counterexamples and a fresh, read-only observation at rest."""
import json
from pathlib import Path

from . import gslt, learn
from .gslt import Call

SEED = learn.CASES[0][:4]
assert learn.CASES[0][3] == learn.CASES[0][4]


def contracts():
    # Give the earlier policy a private name. The wrapper is the kernel's
    # sole entry to the policy. Existing learn and gslt terms stay unchanged.
    inner = learn.contracts()
    if inner.count("contract govern(") != 1:
        raise ValueError("expected one admission contract")
    inner = inner.replace("contract govern(", "contract admit(")
    wrapper = Path(__file__).with_suffix(".rho").read_text().replace("SEED_ROW", json.dumps(SEED))
    return inner + wrapper


def install(run, keys):
    return gslt.kernel(run, keys, learn.NAMES + ", admit", contracts())


def transition(state, actor, signal, deploy):
    """Progress is [], a review ticket, ['Learning', examples], or ['Practice', goal]."""
    facts, active, progress = state
    if actor == "agent" and signal == ["Inspect"] and facts[1] == ["Turn", ["Rest"]]:
        goal = learn.TARGETS[len(active)] if len(active) < len(learn.TARGETS) else "Complete"
        return "Observed", state, ["Quiet"], [deploy, goal, SEED]

    learning = progress[:1] == ["Learning"]
    practice = progress[:1] == ["Practice"]
    if practice and signal[0] == "Propose":
        return "Ignored", state, ["Quiet"], []

    pending = [] if learning or practice else progress
    kind, after, effect, report = learn.transition([facts, active, pending], actor, signal, deploy)
    if kind == "Revise":
        _, key, status, due, want, got = report
        witnesses = dict(progress[1]) if learning else {}
        witnesses[key] = [status, due, want]
        after = [facts, active, ["Learning", witnesses]]
    elif kind == "Adopted":
        after[2] = ["Practice", pending[1]]
    elif kind not in ("Reviewed", "Retired") and (learning or practice):
        # Only Note on the newly learned query can discharge practice.
        if not (practice and kind == "Note" and after[0][3][1][1][:2] == ["Did", progress[1]]):
            after[2] = progress
    return kind, after, effect, report


if __name__ == "__main__":
    from .bound import LOCAL_KEYS
    print(install("0" * 32, LOCAL_KEYS))
