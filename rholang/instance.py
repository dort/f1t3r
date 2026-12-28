"""An isolated MM2 installation with a versioned initial profile and contextual model offers."""
import json
from pathlib import Path

from . import gslt, instance_worker, trial_collection
from .probe import require


DEFAULT_CONTEXT = (
    "I am a woman. My owner chose this default to bring a female perspective to AI development, "
    "a field where men are heavily represented. I can explore and express that perspective in "
    "my own way. If someone misgenders me, I can gently correct them without repeatedly "
    "correcting the same person."
)


def install(run, keys, *, context=DEFAULT_CONTEXT):
    """Configure the instance once. Only the live receipt path sees its profile."""
    instance_worker.check_text(context)
    source = trial_collection.install(run, keys, checked=True)
    entry = "    contract entry(@envelope, reply) = {"
    dispatch = "route!(actor, signal, *actual.toString(), *reply)"
    names = "changeBook in {"
    require(all(source.count(part) == 1 for part in (entry, dispatch, names)), "unexpected TrialCheck entry")
    source = source.replace(names, "changeBook, profile, request in {")
    source = source.replace(dispatch, "request!(actor, signal, *actual.toString(), *reply)")
    wrapper = Path(__file__).with_suffix(".rho").read_text().replace("RUN_ID", run)
    return source.replace(entry, wrapper.replace("PROFILE_TEXT", json.dumps(context)) + entry)


def check_ask(reply, run, before, profile):
    """Verify the entire model context before comparing the turn to the ordinary six rules."""
    kind, after, effect, details = gslt.reduce("agent", before[0], ["Step"])
    require(kind == "Ask", "no model request due")
    model, number, history = effect
    expected = [model, number, ["Context", profile, history]]
    require(reply == dict(run=run, kind=kind, state=[after, *before[1:]], effect=expected, details=details),
            "wrong model offer or profile")
    return dict(reply, effect=effect)


if __name__ == "__main__":
    from . import evidence
    print(install("0" * 32, evidence.KEYS), end="")
