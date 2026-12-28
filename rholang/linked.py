"""Check the two linked Attention queries against the six base rewrites and an independent ledger."""
from pathlib import Path

from . import evidence, gslt, learn, learn_probe, trial_collection
from .probe import require


def extend(collector):
    """Keep earlier installations byte-identical for receipt replay."""
    contracts = Path(__file__).with_suffix(".rho").read_text()
    # The existing collector owns the book. Restore it unchanged on a
    # discrepancy. Only a successful current trial can reach the slot write.
    changes = (
        ("route, publish in {", "route, publish, walkCopy, branchCopy, linkedTrial in {"),
        ("    book!([]) |", "    book!([]) |\n\n" + contracts.rstrip()),
        ("simulate!(start.nth(0), mode, *computed)", "linkedTrial!(start.nth(0), mode, *computed)"),
        ("""match current {
                    [snapshot, filled] => {""",
         """match [current, result] {
                    [[snapshot, filled], ["Witness", branch, discrepancy]] => {
                      book!(current) |
                      if (snapshot == start.nth(0) and not filled.contains(mode)) {
                        out!("Diverged", [ticket, mode, identity, branch, discrepancy])
                      } else { out!("Ignored", []) }
                    }
                    [[snapshot, filled], _] => {"""),
    )
    for original, replacement in changes:
        require(collector.count(original) == 1, "unexpected trial collector")
        collector = collector.replace(original, replacement)
    return collector


def branch(mode, status, *, initial=("Waiting", "Later")):
    """Derive the expected history with the original tool path, including both Results."""
    ledger = learn_probe.Ledger()
    first = ledger.update("B", *initial)
    facts = gslt.initial()
    facts[3] = ["Past", ["Add", ["Did", "ledger", first], ["Nil"]]]

    def advance(actor, signal, expected):
        nonlocal facts
        kind, facts, effect, _ = gslt.reduce(actor, facts, signal)
        require(kind == expected, f"invalid linked control at {expected}")
        return effect

    advance("agent", ["Event", "linked"], "Hear")
    trace = []
    for request in ("Attention", ["B", status, "Now"], "Attention"):
        operation = "ledger" if isinstance(request, list) else request
        n = advance("agent", ["Step"], "Ask")[1]
        effect = advance("helper", ["Answer", n, ["Wants", operation]], "Act")
        value = ledger.answer(request)
        advance("helper", ["Result", n, operation, value], "Note")
        local = operation == "Attention" and mode != "Keep"
        trace.append([["Quiet"] if local and mode == "Replace" else effect, value if local else []])
    last = advance("agent", ["Step"], "Ask")
    advance("helper", ["Answer", last[1], ["Rests"]], "Pause")
    return ["Passed", trace, facts]


def expected(snapshot, mode, *, before_delivery=("Waiting", "Later")):
    _, active, (_, goal, delta) = snapshot
    require(goal == "Attention" and len(active) == 1 and active[0][1] == "Open", "wrong linked lesson")
    return ["Linked", active[0][0], learn.program(active) + delta,
            branch(mode, "Waiting"), branch(mode, "Delivered", initial=before_delivery)]


if __name__ == "__main__":
    print(trial_collection.install("0" * 32, evidence.KEYS, search=True, linked=True), end="")
