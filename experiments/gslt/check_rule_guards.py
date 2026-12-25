"""Offline controls for iterfly's rule proposal. Run with Python 3.10+.

The graphs are explicit interpretations of one step. They do not parse the
proposal or infer links between requests from production observations.
"""
if __package__:
    from .check_extensions import BASE, START, closure, moves
else:
    from check_extensions import BASE, START, closure, moves


# A request can become unknown without a provider receipt, or be closed
# before a bridge starts. An original answer can win reconciliation.
TARGET = BASE + (
    ("sent-A", "Unknown(A)", "unknown"),
    ("sent-A", "Supersede(A,B)", "authorized"),
    ("unknown", "Answer(A)", "ready-A"),
)


def first_blocked(graph, path):
    states = closure(graph, [START])
    for index, label in enumerate(path):
        states = moves(graph, states).get(label)
        if not states:
            return index
    return None


def check_paths():
    ask = ("Hear", "Ask(A,base)")
    held = ask + ("Receipt(A)", "Unknown(A)")
    replace = ("Supersede(A,B)", "Ask(B,base)", "Receipt(B)")
    finish_b = ("Answer(B)", "Run(B)", "Note(B)")
    interrupted = ask + ("Receipt(A)", "Answer(A)", "Run(A)", "Restart")
    # Each bad prefix must be blocked at its final event. Restore one
    # unguarded transition as a control and require the same prefix to pass.
    forbidden = (
        (held + ("Ask(B,base)",), ("unknown", "Ask(B,base)", "sent-B")),
        (held + replace + ("Late(A)", "Run(A)"), ("archived", "Run(A)", "ran-A")),
        (interrupted + ("Run(A)",), ("recovered", "Run(A)", "ran-A")),
    )
    for trace, shortcut in forbidden:
        if first_blocked(TARGET, trace) != len(trace) - 1:
            raise AssertionError(("expected only the last event to be blocked", trace))
        if first_blocked(TARGET + (shortcut,), trace) is not None:
            raise AssertionError(("shortcut was not exercised", shortcut))
        print("blocked only with guard:", *trace)

    allowed = (
        ask + ("Unknown(A)",) + replace + finish_b,
        ask + replace + finish_b,
        held + ("Answer(A)", "Run(A)", "Note(A)"),
        held + replace + ("Late(A)",) + finish_b,
        interrupted + ("Note(A)",),
    )
    for trace in allowed:
        if first_blocked(TARGET, trace) is not None:
            raise AssertionError(("lost continuation", trace))
        print("allowed:", *trace)


def record(deliveries, size, *, check_position):
    """One accepted attempt. Dispatch the next tool when its predecessor is saved."""
    saved = []
    for attempt, position in deliveries:
        if attempt != "A" or len(saved) == size:
            continue
        if check_position and position != len(saved):
            continue
        saved.append(position)
    return tuple(saved)


def check_results(size):
    # The names and arguments may be identical. Identify results by their
    # logical positions. Originals arrive in order, one copy arrives later.
    expected = tuple(range(size))
    originals = tuple(("A", i) for i in expected)
    wrong = total = 0
    for source in expected:
        for gap in range(source + 1, size + 1):
            deliveries = originals[:gap] + (originals[source],) + originals[gap:]
            total += 1
            weak = record(deliveries, size, check_position=False)
            guarded = record(deliveries, size, check_position=True)
            if guarded != expected:
                raise AssertionError(("wrong results", deliveries, guarded))
            if weak != expected:
                wrong += 1
                if wrong == 1:
                    print("first mismatch:", deliveries, "attempt only:", weak, "with position:", guarded)
    # A duplicate after completion is harmless with either rule. Every
    # earlier duplicate takes the next position under the weaker rule.
    if wrong != size * (size - 1) // 2:
        raise AssertionError(("unexpected count", wrong, total))
    print(f"{size} tools, {total} schedules: {wrong} incorrect with attempt only, 0 with position")


if __name__ == "__main__":
    check_paths()
    for size in (2, 3):
        check_results(size)
