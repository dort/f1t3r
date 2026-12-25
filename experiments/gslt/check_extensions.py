"""Compare small, hand-written transition systems for the Iter GSLT proposal.

Run with Python 3.10+ and no dependencies. No shard, shell tools or real services.
None labels are internal steps. Every finite prefix counts as a trace.
"""
from collections import deque
from graphlib import CycleError, TopologicalSorter
from itertools import product

START, DONE = "idle", "done"
Edge = tuple[str, str | None, str]
Graph = tuple[Edge, ...]

# One input, one original attempt, at most one authorized replacement, one tool.
# A receipt is at the service. The bridge may still lose the response.
BASE: Graph = (
    (START, "Hear", "think"),
    ("think", "Ask(A,base)", "sent-A"),
    ("sent-A", "Receipt(A)", "wait-A"),
    ("wait-A", "Answer(A)", "ready-A"),
    ("wait-A", "Unknown(A)", "unknown"),
    ("unknown", "Supersede(A,B)", "authorized"),
    ("authorized", "Ask(B,base)", "sent-B"),
    ("sent-B", "Receipt(B)", "wait-B"),
    ("wait-B", "Late(A)", "archived"),
    ("wait-B", "Answer(B)", "ready-B"),
    ("archived", "Answer(B)", "ready-B"),
    ("ready-B", "Run(B)", "ran-B"),
    ("ran-B", "Note(B)", DONE),
    ("ready-A", "Run(A)", "ran-A"),
    ("ran-A", "Note(A)", DONE),
    ("ran-A", "Restart", "recovered"),
    ("recovered", "Note(A)", DONE),
)


def closure(graph: Graph, states):
    """All states reachable through zero or more internal steps."""
    seen = set(states)
    todo = list(seen)
    while todo:
        current = todo.pop()
        for src, label, dst in graph:
            if src == current and label is None and dst not in seen:
                seen.add(dst)
                todo.append(dst)
    return frozenset(seen)


def moves(graph: Graph, states):
    by_label = {}
    for src, label, dst in graph:
        if src in states and label is not None:
            by_label.setdefault(label, set()).add(dst)
    return {label: closure(graph, targets) for label, targets in by_label.items()}


def difference(left: Graph, right: Graph):
    """Shortest visible trace of left that right cannot match, or None."""
    start = (closure(left, [START]), closure(right, [START]))
    queue = deque([(start, ())])
    seen = {start}
    while queue:
        (a, b), path = queue.popleft()
        other = moves(right, b)
        for label, targets in moves(left, a).items():
            if label not in other:
                return path + (label,)
            pair = (targets, other[label])
            if pair not in seen:
                seen.add(pair)
                queue.append((pair, path + (label,)))
    return None


def progress_risks(graph: Graph):
    """Scan reachable concrete states, including nondeterministic losing branches."""
    reachable = {START}
    todo = [START]
    while todo:
        current = todo.pop()
        for src, _, dst in graph:
            if src == current and dst not in reachable:
                reachable.add(dst)
                todo.append(dst)
    risks = set()
    if reachable - {src for src, _, _ in graph} - {DONE}:
        risks.add("dead end")
    internal = TopologicalSorter()
    for src, label, dst in graph:
        if src in reachable and label is None:
            internal.add(dst, src)
    try:
        internal.prepare()
    except CycleError:
        risks.add("internal cycle")
    return risks


def omit_prompt(graph: Graph) -> Graph:
    return tuple(
        (src, "Ask(A)" if label in {"Ask(A,base)", "Ask(A,index)"} else label, dst)
        for src, label, dst in graph
    )


def check(name, candidate, adds, removes, risks, *, base=BASE):
    extra = difference(candidate, base)
    missing = difference(base, candidate)
    found = progress_risks(candidate)
    if (extra is not None, missing is not None, found) != (adds, removes, risks):
        raise AssertionError((name, extra, missing, found))
    print(name)
    for label, path in (("new", extra), ("lost", missing)):
        if path is not None:
            print(" ", label, "->", " ".join(path))
    if extra is None and missing is None:
        print("  same finite traces")
    for risk in sorted(found):
        print(" ", risk)


def compare():
    # Each addition alone is harmless in this closed context. Together the
    # producer makes the consumer reachable, circumventing the supersede rule.
    producer = (("unknown", None, "hinted"), ("hinted", "Supersede(A,B)", "authorized"))
    consumer = (("hinted", "Ask(B,base)", "sent-B"),)
    index = tuple((src, "Ask(A,index)" if label == "Ask(A,base)" else label, dst)
                  for src, label, dst in BASE)
    # Each example specifies whether new or missing prefixes and risks are expected.
    cases = (
        ("hint producer", BASE + producer, False, False, set()),
        ("hint consumer", BASE + consumer, False, False, set()),
        ("both hints", BASE + producer + consumer, True, False, set()),
        ("late answer acts", BASE + (("archived", "Run(A)", "ran-A"),), True, False, set()),
        ("repeat after restart", BASE + (("recovered", "Run(A)", "ran-A"),), True, False, set()),
        ("recovery removed", tuple(e for e in BASE if e[0] != "recovered"), False, True, {"dead end"}),
        ("silent stall", BASE + (("ready-A", None, "stuck"),), False, False, {"dead end"}),
        ("silent loop", BASE + (("ready-A", None, "ready-A"),), False, False, {"internal cycle"}),
        ("index, full view", index, True, True, set()),
    )
    for case in cases:
        check(*case)
    check("index, omit A prompt", omit_prompt(index), False, False, set(), base=omit_prompt(BASE))


def tasks():
    """Enumerate ordered status lists. Row position is the unique task ID."""
    unchanged = changed = 0
    first_bad = None
    for size in range(5):
        for rows in product(("open", "done", "waiting"), repeat=size):
            before = [i for i, state in enumerate(rows) if state == "open"]
            bad_draft = list(range(size))  # Includes completed work too.
            after = [i for i, state in enumerate(rows) if state in ("open", "waiting")]
            # Independent rule on this three-status domain. Exclude completed rows.
            expected = [i for i in range(size) if rows[i] != "done"]
            if bad_draft != expected and first_bad is None:
                first_bad = rows
            if after != expected:
                raise AssertionError((rows, expected, after))
            if (before != after) != ("waiting" in rows):
                raise AssertionError(rows)
            if before == after:
                unchanged += 1
            else:
                changed += 1
    if first_bad != ("done",) or (unchanged, changed) != (31, 90):
        raise AssertionError((first_bad, unchanged, changed))
    print("open_tasks: smallest failing input for the bad draft:", first_bad)
    print(f"open_tasks: corrected draft: {unchanged} unchanged, {changed} changed")


if __name__ == "__main__":
    compare()
    tasks()
