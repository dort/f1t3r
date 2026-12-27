"""Counterexample-guided MM2 proposals, independent copy trials and two owner decisions."""
import argparse
from copy import deepcopy
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from . import gslt_probe, helpers, learn, mm2
from .probe import require
from .transport import ROOT


class Ledger:
    """Independent simulated service. Knows nothing about MM2 or the candidate implementation."""

    def __init__(self):
        self.rows = {}

    def update(self, key, status, due):
        self.rows.pop(key, None)
        self.rows[key] = status, due
        return ["Row", key, status, due]

    def pages(self, size):
        """Freeze one ordered service view. Every page reports the full row count."""
        require(type(size) is int and size > 0, "invalid page size")
        rows = [[key, *row] for key, row in self.rows.items()]
        return [dict(offset=i, total=len(rows), rows=rows[i:i+size])
                for i in range(0, max(1, len(rows)), size)]

    def answer(self, request):
        if isinstance(request, list):
            return self.update(*request)
        if request == "count":
            return ["Count", str(len(self.rows))]
        require(request in learn.TARGETS, "unknown service operation")
        return ["Ids", [key for key in reversed(self.rows)
                        if self.rows[key][0] in ("Active", "Waiting")
                        and (request == "Open" or self.rows[key][1] == "Now")]]


def turn(issue, ledger, request, number):
    """One complete scripted model conversation returning to rest."""
    operation = "ledger" if isinstance(request, list) else request

    def put(actor, signal, *kinds):
        r, _ = issue(actor, signal)
        require(r["kind"] in kinds, f"expected {kinds} for {signal[0]}, got {r['kind']}")
        return r

    put("agent", ["Event", f"turn.{number}.{operation}"], "Hear")
    ask = put("agent", ["Step"], "Ask")
    n = ask["effect"][1]
    selection = put("helper", ["Answer", n, ["Wants", operation]], "Act", "Note")
    invoked = selection["kind"] == "Act"
    if invoked:
        require(selection["effect"] == ["RunTool", n, operation], "unexpected tool request")
        outcome = ledger.answer(request)
        note = put("helper", ["Result", n, operation, outcome], "Note")
    else:
        require(selection["effect"] == ["Quiet"], "a replacement requested an effect")
        outcome = selection["details"]
        note = selection
    require(note["state"][0][3][1][1] == ["Did", operation, outcome], "answer absent from Past")
    again = put("agent", ["Step"], "Ask")
    require(again["effect"][2] == note["state"][0][3][1], "next model did not see this result")
    done = put("helper", ["Answer", again["effect"][1], ["Rests"]], "Pause")
    return done["state"], dict(operation=operation, invoked=invoked, result=outcome,
                               evidence=selection["details"], prompts=[ask["effect"], again["effect"]])


def script(goal):
    return [goal, ["B", "Waiting", "Later"], goal, ["B", "Waiting", "Now"], goal,
            ["A", "Delivered", "Now"], goal, ["B", "Superseded", "Now"], goal,
            ["A", "Active", "Later"], goal, "Open", "count"]


def fork(snapshot, ledger, mode, workload):
    state = deepcopy(snapshot)
    service = deepcopy(ledger)

    def issue(actor, signal):
        nonlocal state
        kind, state, effect, details = learn.transition(state, actor, signal, "copy")
        return dict(kind=kind, state=state, effect=effect, details=details), "copy"

    decision, _ = issue("owner", ["Decide", snapshot[2][0], mode])
    require(decision["kind"] == ("Kept" if mode == "Keep" else "Adopted"), "copy could not select its mode")
    transcript = []
    for i, request in enumerate(workload):
        state, record = turn(issue, service, request, i)
        transcript.append(record)
    return transcript, state[0], service.rows


def trials(snapshot, ledger):
    original = deepcopy((snapshot, ledger.rows))
    goal = snapshot[2][1]
    workload = script(goal)
    baseline, memory, rows = fork(snapshot, ledger, "Keep", workload)
    summaries = {}
    for mode in learn.MODES:
        if mode == "Keep":
            transcript, final, service = baseline, memory, rows
        else:
            transcript, final, service = fork(snapshot, ledger, mode, workload)
        for i, (old, new) in enumerate(zip(baseline, transcript, strict=True)):
            targeted = old["operation"] == goal
            require(new["prompts"] == old["prompts"] and new["result"] == old["result"],
                    f"{mode} changed the conversation at turn {i}")
            require(new["invoked"] == (old["invoked"] and not (targeted and mode == "Replace")),
                    f"{mode} changed an undeclared effect at turn {i}")
            expected = old["result"] if targeted and mode != "Keep" else old["evidence"]
            require(new["evidence"] == expected, f"{mode} disagreed with the service at turn {i}")
        require(final == memory and service == rows, "conversation or external state diverged")
        summaries[mode] = dict(turns=len(transcript), model_requests=2 * len(transcript),
                               tool_requests=sum(t["invoked"] for t in transcript))
    require((snapshot, ledger.rows) == original, "trial changed the original agent or service")
    return summaries


def propose(issue, active, goal, check_program=None):
    """Learn from one seed and returned failures. The complete suite stays with the checker."""
    base = learn.program(active)
    parent = active[-1][0] if active else "genesis"
    examples = [["a", "Active", "Now", "Yes"]]
    drafts = []
    while True:
        text = mm2.synthesize(base, goal, examples)
        program = mm2.compile_program(text)
        require(program[:len(base)] == base, "learner changed an installed predicate")
        if check_program is not None:
            check_program(program)
        result, ticket = issue("agent", ["Propose", parent, goal, program[len(base):]])
        drafts.append(dict(source=text, verdict=result["kind"], report=result["details"], proposal=ticket))
        if result["kind"] == "Reviewed":
            return result["state"], drafts
        require(result["kind"] == "Revise", "unexpected proposal outcome")
        evidence = result["details"][1:5]
        require(evidence not in examples, "repeated witness")
        examples.append(evidence)


def exercise(issue, choice, check_program=None):
    require(choice in learn.MODES, "expected Keep, Augment or Replace")
    ledger = Ledger()
    issue("owner", None)
    state, _ = turn(issue, ledger, ["A", "Active", "Now"], "seed")
    lessons = []
    for goal in learn.TARGETS:
        reviewed, drafts = propose(issue, state[1], goal, check_program)
        require(reviewed[:2] == state[:2], "proposal changed its starting state")
        copies = trials(reviewed, ledger)
        ticket = reviewed[2][0]
        decision, _ = issue("owner", ["Decide", ticket, choice])
        require(decision["kind"] == ("Kept" if choice == "Keep" else "Adopted"), "wrong decision")
        state, result = turn(issue, ledger, goal, goal)
        require(result["result"] == ["Ids", ["A"]] and result["invoked"] == (choice != "Replace"),
                "the agent did not use the selected behaviour")
        lessons.append(dict(goal=goal, drafts=drafts, copies=copies, outcome=result["result"],
                            external_query=result["invoked"]))
        if choice == "Keep":
            break
    return dict(choice=choice, lessons=lessons, installed=mm2.source(learn.program(state[1])) if state[1] else "")


def check_mork(executable, program):
    """Compare the full ground space before the candidate is even proposed."""
    initial, expected = [], set()
    for key, status, due, *_ in learn.CASES:
        initial.extend([f"(Status {key} {status})", f"(Due {key} {due})"])
        expected.update((pred, key, value) for pred, value in mm2.derive(program, status, due))
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "in.mm2").write_text("\n".join(initial) + "\n" + mm2.source(program))
        subprocess.run([str(executable.resolve()), "run", "--steps", str(len(program)+1),
                        "in.mm2", "out.mm2"], cwd=root, env=dict(os.environ, MORK_ACT_PATH=tmp),
                       timeout=45, check=True, capture_output=True)
        actual = {tuple(fact) for fact in mm2.expressions((root / "out.mm2").read_text())}
        require(actual == expected, f"MORK disagreement: {actual ^ expected}")


def main(protocol="learn"):
    descriptions = {"learn": __doc__, "recover": "Recover each MM2 learning step in a fresh worker.",
                    "parent": "Retire a parent rule while reviewing a dependent change.",
                    "evidence": "Require fresh MM2 trial evidence before activation (offline only)."}
    parser = argparse.ArgumentParser(description=descriptions[protocol])
    parser.add_argument("directory", type=Path)
    parser.add_argument("--choice", choices=learn.MODES if protocol != "parent" else ("Augment", "Replace"))
    if protocol != "evidence":
        parser.add_argument("--if-checkout", type=Path, default=os.getenv("F1T3R_IF_CHECKOUT", ROOT.parent / "if"))
        parser.add_argument("--shard", action="store_true")
    else:
        parser.set_defaults(shard=False, if_checkout=None)
    parser.add_argument("--verify", action="store_true")
    parser.add_argument("--mork", type=Path, help="MORK executable for differential evaluation")
    if protocol == "recover":
        parser.add_argument("--repeat-comparison", action="store_true",
                            help="Discard the first comparison and repeat it from a new Inspect.")
    args = parser.parse_args()
    if protocol == "recover" and args.repeat_comparison:
        protocol = "compare"
    if args.verify:
        if args.shard or args.choice:
            parser.error("verify uses the saved run")
        require(helpers.read(args.directory / "trace.jsonl")[0]["protocol"] == protocol, "wrong trace")
        result = gslt_probe.verify(args.directory)
        if args.mork:
            for lesson in result["lessons"]:
                for draft in lesson["drafts"]:
                    check_mork(args.mork, mm2.compile_program(draft["source"]))
    else:
        if not args.choice:
            parser.error("supply an explicit test-owner decision with --choice")
        check = (lambda program: check_mork(args.mork, program)) if args.mork else None
        result = gslt_probe.drive(args.directory, args.choice, args.if_checkout, args.shard,
                                  protocol=protocol, check_program=check)
    if args.mork:
        result["mork_matches"] = sum(len(lesson["drafts"]) for lesson in result["lessons"])
    if not args.verify:
        (args.directory / "report.json").write_text(json.dumps(result, indent=2) + "\n")
        (args.directory / "installed.mm2").write_text(result["installed"])
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
