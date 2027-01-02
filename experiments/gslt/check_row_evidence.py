"""Check MM2 recovery against settled Open books and omissions in the evidence."""
import argparse
from collections import Counter
from itertools import product
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from rholang import admitted_rows, mm2, ordered_rows, row_worker
from rholang.probe import require

RUN = "0" * 32


def books(program, groups):
    """0 free, 1 admitted, 2 complete. Check c last so d can fail before it."""
    start = ["Begin", "genesis", "Open", program]
    initial, _ = admitted_rows.transition([], "agent", start, "draft", run=RUN)
    for states in product(range(3), repeat=len(groups)):
        progress = initial
        for group, state in zip(groups, states):
            if state:
                command = ["AdmitRows", "draft", list(group)]
                progress, reply = admitted_rows.transition(progress, "runner", command, "claim-" + group, run=RUN)
                require(reply["kind"] == "Admitted", "unexpected refusal")
        for group, state in zip(groups, states):
            if state == 2:
                command = ["FinishRows", "draft", "claim-" + group, group[0]]
                progress, reply = admitted_rows.transition(progress, "runner", command, "finish-" + group, run=RUN)
                require(reply["kind"] == "Checked", "unexpected early lesson")
        _, receipt = admitted_rows.transition(progress, "runner", ["RowAdmissions"], "read", run=RUN)
        yield progress, row_worker.resume(receipt, "read", ordered_rows.scope(RUN), evaluation="draft")


def evidence(progress):
    """Only a complete, verified snapshot can attest Free. A missing read supplies no facts."""
    (_, _, _, results, action), claims = progress
    yield "At", "a"
    for key in ordered_rows.TABLE:
        if key in results:
            writer, verdict = results[key]
            yield ("Agreed" if verdict == ["Agreed"] else "Differs"), key
            yield "Result", key, writer
        else:
            yield "Pending", key
            if key in claims:
                writer, group = claims[key]
                yield "Claim", key, writer, "".join(group)
            else:
                yield "Free", key
    if action[0] in ("Teach", "Covered"):
        yield "Closed", action[-1]


def expected(worker, conclusion):
    """Return the worker's decision and each supporting fact to withhold in a separate control."""
    match worker:
        case ["AdmitRows", "draft", [key]]:
            return ("AdmitRows", key), [("Free", key)]
        case ["Await", "draft", admission, group]:
            require(conclusion[0] == "Resume" and conclusion[1] in group, "wrong outstanding group")
            return ("Await", admission, "".join(group)), [("Claim", conclusion[1])]
        case ["Teach", "draft", closing, writer, ["Witness", key, *_]]:
            return ("Teach", key, closing, writer), [("Closed", closing), ("Result", key)]
        case ["Covered", "draft", closing]:
            return ("Covered", closing), [("Closed", closing)]
    raise ValueError("unexpected worker result")


def views(program):
    # Each control gets its own space of facts even though the draft,
    # synthetic ticket and writer names are deliberately reused.
    for groups in ("hgfeabdc", ("hg", "fe", "ab", "dc")):
        for progress, worker in books(program, groups):
            core, _ = progress
            decision, omissions = expected(worker, core[-1])
            facts = list(evidence(progress))
            yield facts, decision
            for omit in omissions:
                reduced = [fact for fact in facts if fact[:len(omit)] != omit]
                require(len(reduced) == len(facts) - 1, "wrong omission")
                yield reduced, None


def action_tuple(term):
    """Keep nested history fields distinct when comparing MORK output."""
    return tuple(map(action_tuple, term)) if isinstance(term, list) else term


def compare_actions(mork, extension, cases):
    """Run the common ordered prefix followed by the rules for one kind of snapshot."""
    rules = "".join(Path(__file__).with_name(name).read_text()
                    for name in ("first_witness.mm2", extension))
    want, counts = set(), Counter()
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        with (root / "in.mm2").open("w") as stream:
            for index, (facts, decision) in enumerate(cases):
                view = f"v{index}"
                for name, *arguments in facts:
                    print("(" + " ".join([name, view, *arguments]) + ")", file=stream)
                if decision:
                    want.add(("Action", view, *decision))
                counts[decision[0] if decision else "withheld"] += 1
            stream.write(rules)
        subprocess.run([str(mork.resolve()), "run", "--steps", str(len(mm2.expressions(rules)) + 1),
                        "in.mm2", "out.mm2"], cwd=root, env=dict(os.environ, MORK_ACT_PATH=tmp),
                       timeout=90, check=True)
        with (root / "out.mm2").open() as stream:
            actual = {action_tuple(fact) for line in stream if "Action" in line
                      for fact in mm2.expressions(line) if fact[0] == "Action"}
    if actual != want:
        raise ValueError(f"missing {sorted(want - actual)[:3]}, extra {sorted(actual - want)[:3]}")
    return counts


def check(mork, program):
    counts = compare_actions(mork, "row_evidence.mm2", views(program))
    actions = counts.total() - counts["withheld"]
    require(actions == 3**8 + 3**4 and counts["withheld"] == actions + counts["Teach"],
            "incomplete single-row or pair comparison")
    return counts


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mork", required=True, type=Path)
    args = parser.parse_args()
    active = [["Open", [["Status", "Active"]]]]
    for more in ([], [["Open", [["Due", "Now"]]]], [["Open", [["Status", "Waiting"]]]]):
        print(active + more, dict(check(args.mork, active + more)))
