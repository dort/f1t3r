"""Two synthetic model signers. Compare open Start with priority through H."""
from functools import partial
from pathlib import Path
import re

from . import check_replies, pending_query, query_start, task_decision, task_package
from .probe import require
from .task_package import initial

CLIENTS = ("clientA", "clientB")
KEYS = {**task_package.KEYS, **{name: "04" + str(i) * 128 for i, name in enumerate(CLIENTS, 8)}}
WINDOW = 4  # illustrative heights, not a timeout or a retry policy


def install(run, keys, *, preferred):
    require(preferred in ("Either", *CLIENTS), "unknown preference")
    require(set(keys) == set(KEYS) and len(set(keys.values())) == len(KEYS)
            and all(re.fullmatch(r"04[a-f0-9]{128}", key) for key in keys.values()),
            "need nine distinct test public keys")
    source = query_start.install(run, {role: keys[role] for role in task_package.KEYS})
    prefix, old, rest = source.partition("  contract govern(")
    _, entry, routes = rest.partition("  contract entry(")
    require(old and entry, "unexpected model contracts")
    layer = Path(__file__).with_suffix(".rho").read_text()
    source = prefix + layer.replace("PREFERRED", preferred).replace("WINDOW", str(WINDOW)) + entry + routes
    roles = "".join(f'\n            "{keys[name]}" => role!("{name}")' for name in CLIENTS)
    # Keep the original reader's complete MM2 decision and context check.
    for old, new, count in (
        ('["ModelStarted", question, writer] => unpack!(question, writer)',
         '["ModelJob", question, preferred, through, claim] => unpack!(question, [preferred, through, claim])', 1),
        ('=> role!("runner")', '=> role!("runner")' + roles, 1),
        ('data(`rho:deploy:data`)', 'data(`rho:deploy:data`), blockData(`rho:block:data`)', 1),
        ("new info, role, updated in", "new info, blockInfo, role, updated in", 1),
        ("data!(*info) |", "data!(*info) | blockData!(*blockInfo) |", 1),
        ("actual <- info)", "actual <- info; @height, _, _ <- blockInfo)", 1),
        ('if (actor == "runner") {\n                  for (@facts, @store, @job, @decisions <<- cell)',
         'if (actor == "runner" or actor == "clientA" or actor == "clientB") {\n'
         '                  for (@facts, @store, @job, @decisions <<- cell)', 1),
        ('"details": [*actual.toString(), record]', '"details": [*actual.toString(), height, record]', 1),
        ("govern!(actor, signal, *actual.toString(), facts, store, job, *result)",
         "govern!(actor, signal, *actual.toString(), facts, store, job, height, *result)", 2),
    ):
        require(source.count(old) == count, "unexpected model route")
        source = source.replace(old, new)
    check_replies.check(source)
    return source


def transition(state, actor, signal, deploy, *, run, height, preferred):
    """Independent table. Height represents inclusion, never a field of the command."""
    require(type(height) is int and height >= 0 and preferred in ("Either", *CLIENTS), "invalid fixture")
    facts, store, job, decisions = state
    ignored = "Ignored", state, ["Quiet"], []
    if signal == ["QueryAttempt"]:
        if actor not in ("runner", *CLIENTS):
            return ignored
        question, assignment = job, []
        if job[:1] == ["ModelJob"]:
            question, assignment = job[1], job[2:]
        view = pending_query.read([facts, store, question, decisions])
        return "QueryAttempt", state, ["Quiet"], [deploy, height, [assignment, *view] if len(view) == 2 else view]
    if signal in (["Inspect"], ["Refresh"]):
        return task_package.transition(state, actor, signal, deploy, run=run)
    guard = partial(govern, height=height, preferred=preferred)
    return task_decision.transition(state, actor, signal, deploy, run=run, govern=guard)


def govern(state, actor, signal, deploy, *, run, height, preferred):
    facts, store, job = state
    ignored = "Ignored", state, ["Quiet"], []
    if job[:1] == ["ModelJob"]:
        _, question, priority, through, claim = job
        if actor not in CLIENTS or facts[4][:1] != ["Model"]:
            return ignored
        refs = [facts[4][1], *question[1:], store[1]]
        if not claim:
            if signal != ["StartModel", *refs] or (priority not in ("Either", actor) and height <= through):
                return ignored
            active = [*job[:-1], [actor, deploy, height]]
            return "ModelStarted", [facts, store, active], ["Quiet"], [deploy, *refs, actor, height]
        client, winner, _ = claim
        if actor != client:
            return ignored
        prior = [facts, store, ["ModelStarted", question, winner]]
        kind, after, effect, details = query_start.govern(prior, "helper", signal, deploy, run=run)
        if kind == "Note":
            return kind, after, effect, [*details, actor]
        return ignored
    if actor in CLIENTS:
        return ignored
    kind, after, effect, details = query_start.govern(state, actor, signal, deploy, run=run)
    if kind == "Ask" and job[:1] == ["Request"] and store[3]:
        after = [*after[:2], ["ModelJob", after[2], preferred, height + WINDOW, []]]
    return kind, after, effect, details


if __name__ == "__main__":
    print(install("0" * 32, KEYS, preferred="clientA"), end="")
