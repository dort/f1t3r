"""Scripted model answers for the two open_tasks changes. Offline only."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from . import gslt_probe, helpers, mm2, task_model, task_worker
from .probe import require


def isolated(module, **payload):
    """Start either the model script or the reader in its own empty directory."""
    with TemporaryDirectory() as directory:
        worker = Path(directory) / "worker.py"
        worker.write_bytes(Path(module.__file__).read_bytes())
        result = subprocess.run([sys.executable, "-IBS", worker.name], cwd=directory, env={},
                                input=json.dumps(payload),
                                capture_output=True, text=True, timeout=15, check=True)
        return json.loads(result.stdout)


def exercise(submit, choice, *, run, replay, hold_send=False):
    require(choice in ("Keep", "Augment", "Replace"), "choose the second decision")
    decisions, queries = [], []

    def put(role, signal, expected):
        receipt, deploy = submit(role, signal)
        require(receipt["kind"] == expected, f"expected {expected}, saw {receipt['kind']}")
        if expected not in ("Ask", "Installed"):
            require(receipt["effect"] == ["Quiet"], "unexpected live effect")
        return receipt, deploy

    def inspect(kind):
        receipt, read = put("runner", ["Inspect"], "Observed")
        action = (task_worker.inspect(receipt, run, read) if replay else
                  isolated(task_worker, receipt=receipt, run=run, read=read))
        require(action[0] == kind, f"expected {kind} on restart")
        return action

    def ask():
        submitted, _ = put("agent", ["Step"], "Ask")
        recovered = inspect("AwaitAnswer")
        require(recovered[1:] == submitted["effect"][1:], "model offer changed on restart")
        return recovered[1:]

    def start(event):
        _, counter, _, base, *_ = inspect("Idle")
        put("agent", ["Event", counter, base, event], "Hear")
        return ask()

    def answer(number, body, kind):
        return put("helper", ["Answer", number, body], kind)

    def lesson(create, mode):
        n, context = start("create" if create else "include-waiting")
        _, (_, base, current, _, rows), job, _ = context
        require(bool(current) != create and job == ["Lesson", []], "wrong model context")
        if create:
            answer(n, ["Wants", "open_tasks"], "Ignored")
        for attempt in range(1 if create else 2):
            offer = ["AskModel", n, context]
            proposal = task_model.propose(offer) if replay else isolated(task_model, offer=offer)
            draft = proposal[2][3]
            draft[3] = mm2.compile_program(draft[3])
            if attempt:
                answer(n, ["Define", base, [], draft], "Ignored")
            _, ticket = put("helper", proposal, "Proposed")
            put("helper", proposal, "Ignored")
            check = inspect("Check")
            require(check == ["Check", ticket], "worker lost the pending draft")
            put("agent", check, "Ignored")
            bad = not create and attempt == 0
            result, tested = put("runner", check, "Revise" if bad else "Compared")
            put("runner", check, "Ignored")
            require(inspect("Step") == ["Step"], "missing continuation")
            n, context = ask()
            require(context[1][2] == current and context[1][4] == rows and
                    context[3][1] == ["Did", "propose", result["details"]], "check changed live state")
            if bad:
                require(result["details"][-1] == ["Witness", "done", "No", "Yes"], "lost counterexample")
        decision = ["Decide", ticket, tested, mode]
        put("owner", decision, "Ignored")
        answer(n, ["Rests"], "Pause")
        require(inspect("AwaitOwner") == ["AwaitOwner", ticket, tested], "lost comparison")
        put("runner", decision, "Ignored")
        _, writer = put("owner", decision, "Kept" if mode == "Keep" else "Adopted")
        put("owner", decision, "Ignored")
        decisions.append(decision)
        return writer

    def query(expected, shadow=None, *, send=False):
        n, context = start("query-send" if send else "query")
        revision, base, current, _, _ = context[1]
        require(current[-1][:3] == ["open_tasks", "NoArgs", "Ids"], "schema missing from Ask")
        put("owner", ["Rollback", base], "Ignored")
        note, writer = answer(n, ["Wants", "open_tasks"], "Note")
        answer(n, ["Wants", "open_tasks"], "Ignored")
        value = ["Ids", expected]
        require(note["details"] == [base, value, ["Ids", shadow] if shadow else []], "wrong result")
        queries.append([revision, expected])
        if send:
            tag, event, question = context[2]
            require(tag == "Question", "unbound delivery question")
            return ["send.0", "fixture", event, question, n, base, writer, value]
        again, prompt = ask()
        require(prompt[3][1] == ["Did", "open_tasks", value], "result missing from prompt")
        answer(again, ["Rests"], "Pause")

    def interrupt(offer):
        # Each read goes to a new worker. The first stops before submitting.
        stale = inspect("Start")
        start = inspect("Start")
        require(start == stale == ["Start", offer], "different replacement offer")
        put("runner", start, "Ignored")
        put("owner", ["Rollback", offer[5]], "Ignored")
        _, winner = put("helper", start, "Started")
        # Withhold the winning receipt. Nobody has evidence of an outcome.
        put("helper", stale, "Ignored")
        require(inspect("AwaitOutcome") == ["AwaitOutcome", offer, winner], "Start lost")
        put("owner", ["Unknown", offer, offer[6]], "Ignored")
        _, hold = put("owner", ["Unknown", offer, winner], "Held")
        put("owner", ["Rollback", offer[5]], "Ignored")
        put("helper", start, "Ignored")
        put("helper", ["Finish", offer, winner, "SUCCESS"], "Ignored")
        put("agent", ["Step"], "Ignored")
        for _ in range(2):
            final = inspect("AwaitOutcome")
            require(final == ["AwaitOutcome", offer, winner, hold], "hold lost")
        return final

    put("owner", None, "Installed")
    first = lesson(True, "Extend")
    query(["A"])
    second = lesson(False, choice)
    offer = query(["A", "C"] if choice == "Replace" else ["A"],
                  ["A", "C"] if choice == "Augment" else None, send=hold_send)
    if hold_send:
        return dict(choice=choice, decisions=decisions, queries=queries, final=interrupt(offer))
    if choice != "Keep":
        put("agent", ["AddD", second], "Added")
        put("owner", ["Rollback", first], "Ignored")
        put("owner", ["Rollback", second], "Restored")
        put("owner", ["Rollback", second], "Ignored")
        for stale in decisions:
            put("owner", stale, "Ignored")
        query(["A", "D"])
    return dict(choice=choice, decisions=decisions, queries=queries, final=inspect("Idle"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--choice", choices=("Keep", "Augment", "Replace"))
    action.add_argument("--verify", action="store_true")
    parser.add_argument("--hold-send", action="store_true",
                        help="stop the second query with a synthetic Start and no outcome")
    args = parser.parse_args()
    protocol = "task-send" if args.hold_send else "tasks"
    if args.verify:
        require(helpers.read(args.directory / "trace.jsonl")[0]["protocol"] == protocol, "wrong protocol")
        result = gslt_probe.verify(args.directory)
    else:
        result = gslt_probe.drive(args.directory, args.choice, protocol=protocol)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
