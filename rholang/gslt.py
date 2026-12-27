"""The six-rule fragment of iter. Compile the same first-order terms we can run locally."""
from copy import deepcopy
from dataclasses import dataclass
import json
from pathlib import Path
import re

from .bound import bind_signers, invoke
from .protocol import run_id

RULES = json.loads(Path(__file__).with_name("iter_rules.json").read_text())
# Constructor -> result sort followed by the sorts of its children.
GRAMMAR = {
    "State": "Config Turn Counter Memory Pending", "Turn": "Turn Mode", "NoTurn": "Turn",
    "Think": "Mode", "Rest": "Mode", "At": "Counter Nat", "Zero": "Nat", "Next": "Nat Nat",
    "Past": "Memory History", "Nil": "History", "Add": "History Entry History",
    "User": "Entry Text", "Did": "Entry Text Value", "Nagged": "Entry Text", "Rested": "Entry",
    "Ready": "Pending", "Model": "Pending Nat", "Tool": "Pending Nat Text",
    "Step": "Input", "Event": "Input Text", "Answer": "Input Nat Reply", "Result": "Input Nat Text Value",
    "Wants": "Reply Text", "Says": "Reply Text", "Rests": "Reply", "Invoke": "Reply Text",
    "Quiet": "Output", "AskModel": "Output Nat History", "RunTool": "Output Nat Text",
}


def initial():
    return ["State", ["Turn", ["Rest"]], ["At", ["Zero"]], ["Past", ["Nil"]], ["Ready"]]


@dataclass(frozen=True)
class Call:
    signal: list

    def term(self, run, uri):
        # Only lists and closed text literals are sent through the fixture.
        def check(term):
            if isinstance(term, list):
                for part in term:
                    check(part)
            elif not isinstance(term, str) or not re.fullmatch(r"[A-Za-z0-9. _-]{1,192}", term):
                raise ValueError("invalid ground term")
        check(self.signal)
        if not self.signal or not isinstance(self.signal, list):
            raise ValueError("expected a signal")
        return invoke(uri, [run_id(run), self.signal])


def validate(rule):
    """Sort inference on patterns. Right sides can only reuse variables bound on the left."""
    variables = {}

    def check(term, sort, bind):
        if isinstance(term, str) and re.fullmatch(r"\?[a-z]+", term):
            if bind:
                variables.setdefault(term, sort)
            if variables.get(term) != sort:
                raise ValueError(f"unbound or ill-sorted variable {term}")
            return
        if not isinstance(term, list) or not term or term[0] not in GRAMMAR:
            raise ValueError("unknown constructor")
        result, *args = GRAMMAR[term[0]].split()
        if result != sort or len(args) != len(term)-1:
            raise ValueError(f"wrong sort or arity for {term[0]}")
        for child, expected in zip(term[1:], args):
            check(child, expected, bind)

    if rule["actor"] not in ("agent", "helper") or not re.fullmatch("[A-Za-z]+", rule["name"]):
        raise ValueError("invalid rule name or role")
    check(rule["before"], "Config", True)
    check(rule["input"], "Input", True)
    check(rule["after"], "Config", False)
    check(rule["output"], "Output", False)
    return variables


def match(pattern, term, env):
    if isinstance(pattern, str):
        return env.setdefault(pattern, term) == term
    return (isinstance(term, list) and len(pattern) == len(term) and term[0] == pattern[0]
            and all(match(p, t, env) for p, t in zip(pattern[1:], term[1:])))


def substitute(template, env):
    if isinstance(template, str):
        return env[template]
    return [template[0], *(substitute(child, env) for child in template[1:])]


def reduce(actor, facts, signal):
    """Functional rewrite. Neither the facts nor the signal are modified."""
    for rule in RULES:
        env = {}
        if (actor == rule["actor"] and match(rule["before"], facts, env)
                and match(rule["input"], signal, env)):
            return [rule["name"], substitute(rule["after"], env), substitute(rule["output"], env), []]
    return ["Ignored", facts, ["Quiet"], []]


def compile_rule(rule):
    """Rholang binds a variable once. Compile every repeat to a fresh binder and equality guard."""
    validate(rule)
    bindings, guards = {}, []

    def render(term, lhs):
        if isinstance(term, list):
            return "[" + ", ".join([json.dumps(term[0])] + [render(x, lhs) for x in term[1:]]) + "]"
        if not lhs:
            return bindings[term]
        if term not in bindings:
            bindings[term] = "v" + term[1:]
            return bindings[term]
        other = "same" + str(len(guards))
        guards.append(f"{other} == {bindings[term]}")
        return other

    left = f'["{rule["actor"]}", {render(rule["before"], True)}, {render(rule["input"], True)}]'
    body = f'out!(["{rule["name"]}", {render(rule["after"], False)}, {render(rule["output"], False)}, []])'
    if guards:
        body = 'if (' + ' and '.join(guards) + ') { ' + body + ' } else { out!(["Ignored", facts, ["Quiet"], []]) }'
    return f"{left} => {{ {body} }}"


def kernel(run, keys, names, contracts, *, runner=False):
    """Share the six rewrites, private state and authenticated entry across experiments."""
    arms = "\n        ".join(compile_rule(rule) for rule in RULES)
    template = Path(__file__).with_name("kernel.rho").read_text()
    template = template.replace("EXTENSION_NAMES", names).replace("EXTENSION_CONTRACTS", contracts.rstrip())
    template = template.replace("EXTRA_SIGNERS", '\n            "RUNNER_PK" => role!("runner")' if runner else "")
    bound = bind_signers(template, run, keys, runner=runner)
    return bound.replace("BASE_RULES", arms).replace("INITIAL_FACTS", json.dumps(initial()))


def install(run, keys):
    return kernel(run, keys, "collect, evaluate, trial, compare", Path(__file__).with_suffix(".rho").read_text())


def valid(rule):
    return (isinstance(rule, list) and len(rule) == 4 and rule[0] == "Rule"
            and rule[1] in ("Wants", "Says", "Invoke") and isinstance(rule[2], str) and bool(rule[2])
            and rule[3] in (["Collect", "User"], ["Collect", "Did"], ["Collect", "Nagged"]))


def evaluate(actor, facts, signal, selection):
    """Selection is [] or [rule, mode]. Only the exact typed answer invokes a new rule."""
    old = reduce(actor, facts, signal)
    if not selection or actor != "helper" or facts[4][0] != "Model":
        return old
    rule, mode = selection
    _, trigger, name, (_, tag) = rule
    n = facts[4][1]
    if signal != ["Answer", n, [trigger, name]]:
        return old
    h, values = facts[3][1], []
    while h != ["Nil"]:
        _, entry, h = h
        if entry[0] == tag:
            values.append(entry[1])
    result = ["Collected", tag, values]
    if mode == "Augment":
        return [*old[:3], result]
    # A local pure query returns through the same Note rule as an ordinary tool.
    local = [*facts[:4], ["Tool", n, name]]
    note = reduce("helper", local, ["Result", n, name, result])
    return [note[0], note[1], note[2], result]


def compare(snapshot, rule):
    """Fork immutable terms. Each branch returns data only, including any would-be effects."""
    if not valid(rule) or snapshot[1] != ["Turn", ["Rest"]]:
        raise ValueError("need a well-formed proposal at rest")
    event = ["Event", "sample"]
    answer = ["Answer", snapshot[2][1], rule[1:3]]
    control = ["Answer", snapshot[2][1], ["Rests"]]

    def copy(mode):
        selection = [] if mode == "Keep" else [rule, mode]
        heard = evaluate("agent", deepcopy(snapshot), event, selection)
        asked = evaluate("agent", heard[1], ["Step"], selection)
        return [evaluate("helper", asked[1], a, selection) for a in (answer, control)]

    original = copy("Keep")
    overlap = original[0][0] != "Ignored"
    augment = copy("Augment") if overlap else []
    alternate = copy("Replace" if overlap else "Extend")
    if (original[1][0] != "Pause" or alternate[1] != original[1] or alternate[0][0] != "Note"
            or alternate[0][2] != ["Quiet"] or (overlap and (
                augment[0][:3] != original[0][:3] or augment[1] != original[1]))):
        raise ValueError("trial violated the preservation conditions")
    return ["Overlap" if overlap else "Fresh", answer, original, augment, alternate]


def transition(state, actor, signal, deploy):
    """The installed kernel owns activation. A test copy cannot replace the live state."""
    facts, active, pending = state
    op = signal[0]
    resting = facts[1] == ["Turn", ["Rest"]]
    if op == "Propose" and actor == "agent" and resting and not active and not pending:
        if len(signal) == 2 and valid(signal[1]):
            report = compare(facts, signal[1])
            return "Reviewed", [facts, active, [deploy, signal[1], report[0]]], ["Quiet"], report
    if op == "Decide" and actor == "owner" and resting and pending and len(signal) == 3:
        _, ticket, mode = signal
        if ticket == pending[0]:
            if mode == "Keep":
                return "Kept", [facts, active, []], ["Quiet"], []
            allowed = ("Augment", "Replace") if pending[2] == "Overlap" else ("Extend",)
            if mode in allowed:
                return "Adopted", [facts, [ticket, pending[1], mode], []], ["Quiet"], []
    if actor == "owner" and active and resting and signal == ["Retire", active[0]]:
        return "Retired", [facts, [], pending], ["Quiet"], []
    kind, after, effect, info = evaluate(actor, facts, signal, active[1:])
    # The report describes one exact snapshot. A new turn invalidates it.
    return kind, [after, active, pending if kind == "Ignored" else []], effect, info


if __name__ == "__main__":
    # A readable rendering for inspection. These are the synthetic reference identities.
    from .bound import LOCAL_KEYS
    print(install("0" * 32, LOCAL_KEYS))
