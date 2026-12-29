"""Check retirement bounds against MM2 and every compatible serial Open lesson."""
import argparse
from collections import Counter, defaultdict
from itertools import product
from pathlib import Path

from rholang import learn, learn_probe, row_bounds, row_cells
from rholang.probe import require
from rholang.test_search import candidates
from .check_row_evidence import RUN, compare_actions
from .check_row_seal import snapshot


def retirement(state):
    (empty, past), reply = row_bounds.transition((state, []), "owner", ["RetireTest", "draft"], "owner",
                                                run=RUN, strategy="BothWaiting")
    require(not empty and reply["kind"] == "Retired", "retirement failed")
    return past[0] if past else None


def observation(entry, *, ids=None):
    """Use Nil for missing writers in the fixed-width MM2 comparison."""
    def symbol(writer):
        return writer if ids is None else ids.get(writer, "outside")

    def fields(row):
        return ("Gap", "Nil") if row == ["Gap"] else (row[0], symbol(row[1]))

    ticket, seal, owner, a, b, c, d, bounds = entry
    if seal:
        label = ("Sealed", symbol(ticket), seal[1] if seal[0] == "Teach" else "Covered", symbol(seal[-1]))
    else:
        label = ("Unsealed", symbol(ticket), "Nil", "Nil")
    return (*label, symbol(owner), symbol(a), symbol(b), *fields(c), *fields(d), *bounds)


def cases(drafts):
    for program in drafts:
        start = ["Begin", "genesis", "Open", program]
        initial, _ = row_cells.transition([], "agent", start, "draft", run=RUN)
        for mask in product((False, True), repeat=len(row_cells.ORDER)):
            live, rows = snapshot(initial, mask)
            sealed, reply = row_cells.transition(live, "runner", ["SealRows", "draft"], "seal", run=RUN)
            for state in ([live, sealed] if reply["kind"] == "Sealed" else [live]):
                status = ("Sealed", "draft", *state[-1]) if state[-1] else ("Unsealed", "draft")
                facts = [*rows, status, ("Retired", "draft", "owner")]
                entry = retirement(state)
                yield facts, observation(entry) if entry else None
                if entry:
                    # Omit a premise, or retire another attempt with identical clauses.
                    for i, fact in enumerate(facts):
                        if fact[1] in ("a", "b", "c", "d", "draft"):
                            yield facts[:i] + facts[i + 1:], None
                    yield [*facts[:-1], ("Retired", "other", "owner")], None
                    if state[-1]:
                        wrong = "d" if state[-1][1] == "c" else "c"
                        yield [*rows, ("Sealed", "draft", "Teach", wrong, "seal"), facts[-1]], None


def interruptions(drafts):
    """Group by observed c/d results only. Compare with the true serial first discrepancy."""
    possible = defaultdict(set)
    projections = {}
    counts = Counter()
    for program in drafts:
        serial = learn.example(program, "Open")
        if serial[0] == "Witness" and serial[1] in ("a", "b"):
            continue
        lesson = "Covered" if serial[0] == "Passed" else serial[1]
        initial, _ = row_cells.transition([], "agent", ["Begin", "genesis", "Open", program], "draft", run=RUN)
        for c, d in product((False, True), repeat=2):
            state, _ = snapshot(initial, (True, True, c, d, False, False, False, False))
            entry = retirement(state)
            require(entry and entry[1] == [], "unexpected retirement")
            _, _, _, _, _, now, later, scores = entry
            evidence = now[0], later[0]
            possible[evidence].add(lesson)
            require(projections.setdefault(evidence, scores) == scores, "used unobserved evidence")
            for name, score in zip(row_cells.STRATEGIES, scores, strict=True):
                counts[name, score] += 1

    for evidence, lessons in possible.items():
        for keys, score in zip(({"c"}, {"c", "d"}), projections[evidence], strict=True):
            expected = "Fits" if lessons <= keys else "Longer" if lessons.isdisjoint(keys) else "Unknown"
            require(score == expected, "bounds do not match the compatible drafts")
    return dict(possible), counts


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mork", type=Path, required=True)
    args = parser.parse_args()
    drafts = list(candidates("Open"))
    for draft in drafts:
        learn_probe.check_mork(args.mork, draft)
    print(dict(compare_actions(args.mork, "row_bounds.mm2", cases(drafts))))
    print(interruptions(drafts))
