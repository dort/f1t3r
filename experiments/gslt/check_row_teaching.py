"""Compare isolated early seals with a complete scan and with ordered Open teaching."""
import argparse
from collections import Counter
from itertools import product
from pathlib import Path

from rholang import learn, learn_probe, mm2, row_cells, row_teaching, row_worker, search
from rholang.probe import require
from .check_row_evidence import RUN, compare_actions


def histories():
    for mask in product((False, True), repeat=7):
        yield "a" + "".join(key for key, used in zip(row_cells.ORDER[1:], mask, strict=True) if used)


def pool(training):
    """Full-scan control. Keep all 36 original candidates in their search order before filtering."""
    remaining = []
    for program in search.candidates("Open"):
        errors = [k for k, status, due, label, _ in learn.CASES
                  if (("Open", "Yes") in mm2.derive(program, status, due)) != (label == "Yes")]
        if not any(k in training for k in errors):
            remaining.append((program, errors))
    scores = Counter(k for _, errors in remaining for k in errors)
    return remaining, scores


def transition(state, signal, deploy, training, role="runner"):
    return row_cells.transition(state, role, signal, deploy, run=RUN, training=training)


def begin(program, training):
    state, reply = transition([], ["Begin", "genesis", "Open", program], "draft", training, "agent")
    require(reply["kind"] == "Begun", "failed to open the comparison")
    return state


def check(state, key, training):
    state, reply = transition(state, ["CheckRow", "draft", key], "by-" + key, training)
    require(reply["kind"] == "Checked", "repeated or failed check")
    return state


def observe(state, training):
    _, receipt = transition(state, ["RowSnapshot"], "read", training)
    action = row_teaching.observe(receipt, "read", run=RUN, ticket="draft", program=state[2], training=training)
    match action:
        case ["Gap", key]:
            return "Gap", key
        case ["Ready"]:
            return ("Ready",)
        case ["Teach", "draft", writer, source, ["Witness", key, *_]]:
            return "Teach", key, writer, source
        case ["Covered", "draft", writer]:
            return "Covered", writer
    raise ValueError("unexpected teaching observation")


def cases(examples):
    for training in examples:
        remaining, scores = pool(training)
        order = sorted(row_cells.ORDER, key=scores.__getitem__, reverse=True)
        rule = row_teaching.policy(training)
        require(dict(rule[2]) == {k: scores[k] for k in row_cells.ORDER}, "wrong installation scores")
        for program, errors in remaining:
            winner = max(errors, key=scores.__getitem__) if errors else None
            full = begin(program, training)
            for key in row_cells.ORDER:
                full = check(full, key, training)
            for mask in product((False, True), repeat=8):
                book = {k: full[3][k] for k, done in zip(row_cells.ORDER, mask, strict=True) if done}
                state = [*full[:3], book, []]
                # Feed the common MM2 prefix rules positions, keeping the
                # key and actual writer separate. Only an explicit hole is Pending.
                facts = [("At", "a")]
                for position, key in zip(row_cells.ORDER, order, strict=True):
                    if key in book:
                        facts.extend([("Differs" if key in errors else "Agreed", position),
                                      ("Checked", position, key, book[key][0])])
                    else:
                        facts.extend([("Pending", position), ("Hole", position, key)])
                policy = ("Policy", "MostEliminated", "draft")
                unsealed = ("Unsealed", "draft")
                before = observe(state, training)
                yield [*facts, policy, unsealed], before
                yield [*facts, unsealed], None
                yield [*facts, policy], None
                after, reply = transition(state, ["SealRows", "draft"], "seal", training)
                if before[0] == "Gap":
                    require(after == state and reply["kind"] == "Gap" and reply["details"] == ["draft", before[1]],
                            "a higher priority gap did not block sealing")
                    continue
                expected = ("Teach", winner, "seal", "by-" + winner) if winner else ("Covered", "seal")
                require(reply["kind"] == "Sealed" and observe(after, training) == expected,
                        "different lesson or writer from full scan")
                sealed = ("Sealed", "draft", *after[-1])
                yield [*facts, policy, sealed], expected
                yield [*facts, policy, ("Sealed", "other", *after[-1])], None
                if winner:
                    other = next((k for k in errors if k != winner and k in book), "a")
                    yield [*facts, policy, ("Sealed", "draft", "Teach", other, "seal")], None
                    missing = [f for f in facts if not (f[0] == "Checked" and f[2] == winner)]
                    yield [*missing, policy, sealed], None


def path(initial, *, ranked, scan=False):
    """Model a new copy after each lesson. Count only checks of the proposed drafts."""
    training = initial
    examples = [row[:4] for row in learn.CASES if row[0] in initial]
    steps = []
    while True:
        program = mm2.compile_program(mm2.synthesize([], "Open", examples))
        remaining, scores = pool(training)
        require(program == remaining[0][0], "search order changed")
        errors = remaining[0][1]
        settings = training if ranked else None
        run = f"{len(steps) + 1:032x}"
        ticket = "draft-" + run

        def issue(state, signal, writer, role="runner"):
            return row_cells.transition(state, role, signal, writer, run=run, training=settings)

        state, _ = issue([], ["Begin", "genesis", "Open", program], ticket, "agent")
        order = row_teaching.priority(state[1][4]) if ranked and not scan else row_cells.ORDER
        for key in order:
            state, reply = issue(state, ["CheckRow", ticket, key], key + run)
            require(reply["kind"] == "Checked", "failed to check the proposed draft")
            if not scan and state[3][key][1][0] == "Witness":
                break
        sealed, reply = issue(state, ["SealRows", ticket], "seal" + run)
        require(reply["kind"] == "Sealed", "missing decision")
        _, receipt = issue(sealed, ["RowSnapshot"], "read" + run)
        if ranked:
            decision = row_teaching.observe(receipt, "read" + run, run=run, ticket=ticket,
                                            program=program, training=settings)
        else:
            decision = row_worker.resume(receipt, "read" + run, row_cells.scope(run), ticket)
        if not errors:
            require(decision == ["Covered", ticket, "seal" + run] and len(sealed[3]) == 8, "incomplete coverage")
            return steps + [(program, "Covered", 8)]
        chosen = max(errors, key=scores.__getitem__) if ranked else errors[0]
        require(decision[:4] == ["Teach", ticket, "seal" + run, chosen + run], "wrong lesson writers")
        _, key, status, due, want, _ = decision[-1]
        require(key == chosen and key not in training, "wrong next example")
        steps.append((program, key, len(sealed[3])))
        examples.append([key, status, due, want])
        training += key


def compare(examples):
    totals = Counter()
    for training in examples:
        ordinary = path(training, ranked=False)
        early = path(training, ranked=True)
        scan = path(training, ranked=True, scan=True)
        require([s[:2] for s in early] == [s[:2] for s in scan], "short scan changed the teaching path")
        require(ordinary[-1][0] == early[-1][0], "different final Open rule")
        work = [sum(step[2] for step in steps) for steps in (ordinary, early, scan)]
        totals.update(dict(histories=1, ordinary=work[0], ranked=work[1], scan=work[2],
                           changed=int([s[:2] for s in early] != [s[:2] for s in ordinary]),
                           fewer_drafts=int(len(early) < len(ordinary)), more_drafts=int(len(early) > len(ordinary)),
                           fewer_checks=int(work[1] < work[0]), more_checks=int(work[1] > work[0])))
    return totals


def other_drafts():
    """Price one draft at a time, including consistent programs the learner would skip."""
    counts = Counter()
    slower = []
    for training in histories():
        remaining, _ = pool(training)
        order = row_teaching.priority(row_teaching.policy(training))
        for index, (program, errors) in enumerate(remaining):
            ordinary = row_cells.ORDER.index(errors[0]) + 1 if errors else 8
            ranked = min((order.index(k) + 1 for k in errors), default=8)
            counts["first" if index == 0 else "other",
                   "less" if ranked < ordinary else "more" if ranked > ordinary else "equal"] += 1
            if ranked > ordinary:
                slower.append((training, program, ordinary, ranked))
    return counts, slower


def verify(mork):
    for program in search.candidates("Open"):
        learn_probe.check_mork(mork, program)
    # Keep each MORK space bounded. A view ID is local to its space.
    examples = list(histories())
    counts = Counter()
    for start in range(0, len(examples), 16):
        counts.update(compare_actions(mork, "row_teaching.mm2", cases(examples[start:start + 16])))
    require(counts["Gap"] + counts["Ready"] == 264 * 256 and
            counts["Ready"] == counts["Teach"] + counts["Covered"], "incomplete comparison")
    return counts


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mork", type=Path)
    args = parser.parse_args()
    print("seed", dict(compare(["a"])))
    print("other training sets", dict(compare(list(histories())[1:])))
    print("individual drafts", other_drafts())
    if args.mork:
        print("MORK", dict(verify(args.mork)))
