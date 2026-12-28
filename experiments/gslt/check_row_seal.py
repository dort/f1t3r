"""Compare a request to seal with a committed MM2 lesson on all bounded Open drafts."""
import argparse
from itertools import product
from pathlib import Path

from rholang import learn, learn_probe, retired_rows, row_cells, row_worker
from rholang.probe import require
from rholang.test_search import candidates
from .check_row_evidence import RUN, compare_actions


def outcome(state):
    _, receipt = row_cells.transition(state, "runner", ["RowSnapshot"], "read", run=RUN)
    action = row_worker.resume(receipt, "read", row_cells.scope(RUN), "draft")
    match action:
        case ["CheckRow", "draft", key]:
            return "CheckRow", key
        case ["SealRows", "draft"]:
            return ("SealRows",)
        case ["Teach", "draft", writer, source, ["Witness", key, *_]]:
            require(action[-1] == learn.example(state[2], "Open"), "different serial witness")
            return "Teach", key, writer, source
        case ["Covered", "draft", writer]:
            require(learn.example(state[2], "Open")[0] == "Passed", "wrong coverage")
            return "Covered", writer
    raise ValueError("unexpected replacement action")


def live_case(state, facts):
    """Only a verified live snapshot can supply a single consistent seal status."""
    expected = ("Sealed", *state[-1]) if state[-1] else ("Unsealed", "Yes")
    statuses = [fact for fact in facts if fact[0] in ("Unsealed", "Sealed", "Archived")]
    require(statuses == [expected], "missing, contradictory or unrelated seal status")
    return facts, outcome(state)


def archived_case(state, facts):
    """Retire this exact book on a copy. Its prefix is still provable but never actionable."""
    retired, _ = retired_rows.transition((state, []), "owner", ["RetireTest", "draft"], "retire", run=RUN)
    _, receipt = retired_rows.transition(retired, "runner", ["RetiredRows", "draft"], "read", run=RUN)
    history = retired_rows.history(receipt, "read", RUN, "draft", "retire")
    require(history["book"] == state[3] and history["seal"] == state[4], "lost historical evidence")
    return [*facts, ("Archived", history["retirement"], *(history["seal"] or ["Unsealed"]))], None


def snapshot(initial, mask):
    """Supply a complete set of row facts for one subset of the settled checks."""
    state = initial
    facts = [("At", "a")]
    for key, done in zip(row_cells.ORDER, mask, strict=True):
        if not done:
            facts.append(("Pending", key))
            continue
        cmd = ["CheckRow", "draft", key]
        state, _ = row_cells.transition(state, "runner", cmd, "by-" + key, run=RUN)
        writer, result = state[3][key]
        facts.extend([("Agreed" if result == ["Agreed"] else "Differs", key), ("Result", key, writer)])
    return state, facts


def cases(drafts):
    for draft in drafts:
        start = ["Begin", "genesis", "Open", draft]
        initial, _ = row_cells.transition([], "agent", start, "draft", run=RUN)
        for mask in product((False, True), repeat=len(row_cells.ORDER)):
            state, facts = snapshot(initial, mask)

            # Facts about the rows alone never establish the state of the seal.
            live, before = live_case(state, [*facts, ("Unsealed", "Yes")])
            yield live, before
            yield archived_case(state, facts)
            yield facts, None
            after, reply = row_cells.transition(state, "runner", ["SealRows", "draft"], "commit", run=RUN)
            if before[0] == "CheckRow":
                require(reply["kind"] == "Gap" and after == state, "gap did not block sealing")
                continue
            require(reply["kind"] == "Sealed", "lost prefix decision")
            sealed = ("Sealed", *after[-1])
            live, decision = live_case(after, [*facts, sealed])
            yield live, decision
            yield archived_case(after, facts)
            if decision[0] == "Teach":
                key = decision[1]
                # A seal for another key cannot justify this particular lesson.
                other = "d" if key != "d" else "c"
                yield [*facts, ("Sealed", "Teach", other, "commit")], None
                missing = [f for f in facts if f[:2] != ("Result", key)]
                yield [*missing, ("Unsealed", "Yes")], None
                yield [*missing, sealed], None
            else:
                yield [*facts, ("Sealed", "Teach", "a", "commit")], None


def check(mork):
    drafts = list(candidates("Open"))
    for program in drafts:
        learn_probe.check_mork(mork, program)
    counts = compare_actions(mork, "row_seal.mm2", cases(drafts))
    counts["archives"] = counts["CheckRow"] + counts["SealRows"] + counts["Teach"] + counts["Covered"]
    counts["controls"] = counts.pop("withheld") - counts["archives"]
    require(len(drafts) == 36 and counts["CheckRow"] + counts["SealRows"] == len(drafts) * 2**8
            and counts["SealRows"] == counts["Teach"] + counts["Covered"]
            and counts["controls"] == len(drafts) * 2**8 + 3 * counts["Teach"] + counts["Covered"],
            "incomplete before and after comparison")
    return counts


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mork", type=Path, required=True)
    print(dict(check(parser.parse_args().mork)))
