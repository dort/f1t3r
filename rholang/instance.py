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
BASE_TEXT = "List the matching promise IDs in order."
TRIAL_TEXT = "List the matching promise IDs in order and explain the first match."


def install(run, keys, *, context=DEFAULT_CONTEXT, prompts=False):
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
    source = source.replace(entry, wrapper + entry)
    if prompts:
        source = with_prompts(source, run)
    return source.replace("PROFILE_TEXT", json.dumps(context))


def with_prompts(source, run):
    """An independent rendering. Leave the trial snapshots and original six rules unchanged."""
    contracts = Path(__file__).with_name("prompt.rho").read_text().replace("RUN_ID", run)
    contracts = contracts.replace("BASE_TEXT", json.dumps(BASE_TEXT)).replace("TRIAL_TEXT", json.dumps(TRIAL_TEXT))
    entry = "    contract entry(@envelope, reply) = {"
    initial = json.dumps(gslt.initial())
    prompt = f'["Prompt", "1", *installed.toString(), {json.dumps(BASE_TEXT)}]'
    write = f'''cell!(after, chosen, waiting) |
                reply!({{"run": "{run}", "kind": kind, "state": [after, chosen, waiting],
                        "effect": effect, "details": reported}})'''
    for original, replacement in (
        (f"cell!({initial}, [], [])", f'cell!({initial}, [], [], {prompt}, "")'),
        ("profile, request in {", "profile, request, finishTurn, changePrompt, promptRequest in {"),
        ("@progress <- cell", "@progress, @prompt, @question <- cell"),
        (write, "finishTurn!(after, chosen, waiting, prompt, question, identity, kind, effect, reported, *reply)"),
        ("request!(actor, signal, *actual.toString()", "promptRequest!(actor, signal, *actual.toString()"),
        (entry, contracts + entry),
    ):
        require(source.count(original) == 1, "unexpected profile route")
        source = source.replace(original, replacement)
    return source


def check_ask(reply, run, before, profile, *, prompt=None):
    """Verify the entire model context before comparing the turn to the ordinary six rules."""
    kind, after, effect, details = gslt.reduce("agent", before[0], ["Step"])
    require(kind == "Ask", "no model request due")
    model, number, history = effect
    body = history if prompt is None else ["WithPrompt", prompt, history]
    expected = [model, number, ["Context", profile, body]]
    require(reply == dict(run=run, kind=kind, state=[after, *before[1:]], effect=expected, details=details),
            "wrong model offer or profile")
    return dict(reply, effect=effect)


if __name__ == "__main__":
    import argparse
    from . import evidence
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prompts", action="store_true", help="include the fixed prompt rollback experiment")
    print(install("0" * 32, evidence.KEYS, prompts=parser.parse_args().prompts), end="")
