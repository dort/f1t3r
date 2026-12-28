"""Compare journal-free slot evidence and the ordered prefix on every bounded Open book."""
import argparse
from itertools import product
from pathlib import Path

from rholang import learn, learn_probe, row_cells, slot_admission
from rholang.probe import require
from rholang.test_search import candidates
from .check_row_evidence import RUN, compare_actions


def step(state, signal, writer, kind, role="runner"):
    state, reply = slot_admission.transition(state, role, signal, writer, run=RUN)
    require(reply["kind"] == kind, "unexpected slot transition")
    return state


def books(program):
    initial = step(([], None), ["Begin", "genesis", "Open", program], "draft", "Begun", "agent")
    others = [k for k in row_cells.ORDER if k != "c"]
    for mask in product((False, True), repeat=len(others)):
        state = initial
        for key, done in zip(others, mask, strict=True):
            if done:
                state = step(state, ["CheckRow", "draft", key], "by-" + key, "Checked")
        yield state
        admitted = step(state, ["AdmitRow", "draft", "c"], "claim", "Admitted")
        yield admitted
        yield step(admitted, ["FinishRow", "draft", "c", "claim"], "by-c", "Checked")


def snapshot(state, program):
    _, reply = slot_admission.transition(state, "runner", ["SlotSnapshot"], "read", run=RUN)
    result = slot_admission.observe(reply, "read", run=RUN, ticket="draft", program=program, isolated=False)
    require(result["commands"] == [], "issued a command without a journal")
    _, (_, _, _, book, seal), claim = reply["details"]
    facts = [("At", "a"), (claim[0], "c", *claim[1:])]
    for key in row_cells.ORDER:
        if key in book:
            writer, verdict = book[key]
            facts.extend([("Result", key, writer), ("Agreed" if verdict == ["Agreed"] else "Differs", key)])
        else:
            facts.append(("Pending", key))
    facts.append(("Sealed", *seal) if seal else ("Unsealed", "Yes"))

    # MM2 derives the prefix from the installed order, independently
    # of these expected observations from the replacement worker.
    slot = result["slot"]
    fields = tuple(slot + ["Nil"] * (3 - len(slot)))
    match result["prefix"]:
        case ["Gap", key]:
            return facts, (*fields, "Gap", key)
        case ["Ready"]:
            return facts, (*fields, "Ready")
        case ["Teach", "draft", closer, finder, witness]:
            require(witness == learn.example(program, "Open"), "different lesson")
            return facts, (*fields, "Teach", witness[1], closer, finder)
        case ["Covered", "draft", closer]:
            require(learn.example(program, "Open")[0] == "Passed", "different coverage")
            return facts, (*fields, "Covered", closer)
    raise ValueError("unknown prefix")


def controls(facts):
    # Remove each c premise separately, even if an earlier failure
    # determines the lesson. Also try omitting the seal status.
    for i, fact in enumerate(facts):
        if fact[0] in ("Sealed", "Unsealed") or fact[1] == "c":
            yield facts[:i] + facts[i + 1:], None


def cases(drafts):
    for program in drafts:
        for state in books(program):
            facts, result = snapshot(state, program)
            yield facts, result
            yield from controls(facts)
            if result[3] == "Ready":
                sealed = step(state, ["SealRows", "draft"], "seal", "Sealed")
                facts, after = snapshot(sealed, program)
                require(after[:3] == result[:3] and after[3] in ("Teach", "Covered"), "seal changed c")
                yield facts, after
                yield from controls(facts)


def check(mork):
    drafts = list(candidates("Open"))
    # Each stage has 128 unsealed books per draft. Count the additional
    # sealed copies independently from the serial first failure. For an
    # earlier failure, c is unconstrained. Otherwise c must be complete.
    free = complete = len(drafts) * 128
    for draft in drafts:
        learn_probe.check_mork(mork, draft)
        example = learn.example(draft, "Open")
        last = "h" if example[0] == "Passed" else example[1]
        suffix = row_cells.ORDER[row_cells.ORDER.index(last) + 1:]
        if "c" in suffix:
            free += 2 ** (len(suffix) - 1)
            complete += 2 ** (len(suffix) - 1)
        else:
            complete += 2 ** len(suffix)
    counts = compare_actions(mork, "slot_admission.mm2", cases(drafts))
    require(len(drafts) == 36 and counts == dict(Free=free, Admitted=free, Completed=complete,
                                                withheld=6 * free + 4 * complete),
            "incomplete slot comparison")
    return counts


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mork", required=True, type=Path)
    print(dict(check(parser.parse_args().mork)))
