"""Freeze a request recipe on a separate copy of the indexed MM2 controller."""
from pathlib import Path

from . import check_replies, model_clients, model_index
from .model_index import initial
from .probe import require

SWITCH = 1015  # First Ask height using the second spelling in this fixture.


def recipe_guard():
    """Validate the original Ask height, even across a change before Start or Report."""
    boundary = SWITCH + model_clients.WINDOW
    return f'''((recipe == "Spaced1" and through < {boundary}) or
                 (recipe == "Compact1" and not (through < {boundary})))'''


def answer_guard(source):
    """Reuse the installed predicate for evidence that must never run the tool."""
    guard = "actor == client and " + recipe_guard() + ' and (signal == ["AnswerModel",'
    require(source.count(guard) == 1, "missing versioned answer guard")
    start = source.index(guard)
    valid = source[start:source.index(") {", start)]
    require(valid.count('signal == ["AnswerModel",') == 2, "expected both response spellings")
    return valid


def install(run, keys, *, preferred):
    source = model_index.install(run, keys, preferred=preferred)
    layer = Path(__file__).with_suffix(".rho").read_text()
    layer = layer.replace("PREFERRED", preferred).replace("WINDOW", str(model_clients.WINDOW))
    layer = layer.replace("SWITCH", str(SWITCH))
    # Add one field to the assignment throughout Ask, Start, QueryAttempt
    # and Note. Both client commands name [repair writer, recipe]. Keep
    # the provider's assignment metadata and the tool offer unchanged.
    ask = f'''out!("Ask", after, chosen, ["ModelJob", waiting, "{preferred}", height + {model_clients.WINDOW}, []],
                     ["Quiet"], details)'''
    known = recipe_guard()
    for old, new, count in (
        ("queryAttempt, archive,", "freezeRequest, queryAttempt, archive,", 1),
        ("  contract queryAttempt(", layer + "\n  contract queryAttempt(", 1),
        (ask, '''{
                  new frozen in {
                    freezeRequest!(waiting, height, *frozen) |
                    for (@pending <- frozen) { out!("Ask", after, chosen, pending, ["Quiet"], details) }
                  }
                }''', 1),
        ("preferred, through, claim]", "preferred, through, claim, recipe]", 3),
        ('signal == ["StartModel", n, input, ask, store.nth(1)]',
         f'''{known} and
                signal == ["StartModel", n, input, ask, [store.nth(1), recipe]]''', 1),
        ("preferred, through, [actor, identity, height]]", "preferred, through, [actor, identity, height], recipe]", 1),
        ("input, ask, store.nth(1), actor, height]", "input, ask, [store.nth(1), recipe], actor, height]", 1),
        ('if (actor == client and (signal == ["AnswerModel",',
         f'if (actor == client and {known} and (signal == ["AnswerModel",', 1),
        ('["AnswerModel", n, input, ask, store.nth(1),', '["AnswerModel", n, input, ask, [store.nth(1), recipe],', 2),
        ('["Note", ["ModelJob", ["Question", _, _], _, _, _]]',
         '["Note", ["ModelJob", ["Question", _, _], _, _, _, _]]', 1),
        ("[priority, through, [client, start, at]]", "[priority, through, [client, start, at], recipe]", 2),
    ):
        require(source.count(old) == count, f"unexpected indexed controller near {old}")
        source = source.replace(old, new)
    check_replies.check(source)
    return source


def transition(state, actor, signal, deploy, *, run, height, preferred):
    """Project the existing MM2 checks, carrying the recipe through the winning claim."""
    facts, store, job, *rest = state
    active = job[:1] == ["ModelJob"]
    if active:
        require(len(job) == 6, "missing request recipe")
        *job, recipe = job
        if signal[:1] in (["StartModel"], ["AnswerModel"]):
            expected = "Spaced1" if job[3] - model_clients.WINDOW < SWITCH else "Compact1"
            if recipe != expected or len(signal) < 5 or signal[4] != [store[1], recipe]:
                return "Ignored", state, ["Quiet"], []
            signal = [*signal[:4], store[1], *signal[5:]]
    kind, after, effect, details = model_index.transition(
        [facts, store, job, *rest], actor, signal, deploy, run=run, height=height, preferred=preferred)
    if after[2][:1] == ["ModelJob"]:
        if kind == "Ask":
            recipe = "Spaced1" if height < SWITCH else "Compact1"
        after[2] = [*after[2], recipe]
        if kind == "ModelStarted":
            details[4] = [store[1], recipe]
        elif kind == "QueryAttempt" and len(details[2]) == 3:
            details[2][0].append(recipe)
    if active and kind == "Note":
        # Only the newly allocated entry changes. The previous link and
        # all entries written by earlier Notes are immutable.
        _, record, _ = after[5][tuple(after[4][0])]
        if record[:1] == ["ModelNote"]:
            record[1].append(recipe)
    return kind, after, effect, details


if __name__ == "__main__":
    print(install("0" * 32, model_clients.KEYS, preferred="clientA"), end="")
