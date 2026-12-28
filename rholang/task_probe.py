"""Scripted model answers for open_tasks changes. Offline only."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from . import batch_worker, gslt_probe, helpers, mm2, task_model, task_worker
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


def collect_pages(pages, run, writer, fetch, *, replay=False):
    """Keep the verified prefix at the coordinator and replace the reader after each page."""
    while True:
        payload = dict(pages=pages, writer=writer, run=run)
        view = batch_worker.recover_pages(**payload) if replay else isolated(batch_worker, **payload)
        if "next_page" not in view:
            return view
        pages.append(fetch(view["next_page"]))


def exercise(submit, choice, *, run, replay, hold_send=False, destination=None, buffering=False,
             correction=False, restore=False, recover_decisions=False, race=False, batch=False,
             recover_batch=False):
    require(choice in ("Keep", "Augment", "Replace"), "choose the second decision")
    require(not restore or correction, "worker restoration needs the correction run")
    require(not recover_decisions or restore, "decision recovery needs the restoration run")
    require(not race or recover_decisions, "competing drafts need decision recovery")
    require(not batch or (recover_decisions and not race), "batch needs the separate decision controller")
    require(not recover_batch or batch, "batch recovery needs the two-call form")
    require(not (buffering or correction) or destination is not None, "buffering requires confirmation")
    hold_send = hold_send or destination is not None
    decisions, queries = [], []
    winners = {}
    rival = original = None
    views = []
    saved = None
    expected_batch = {}
    earlier_call = earlier_result = None

    def put(role, signal, expected):
        receipt, deploy = submit(role, signal)
        require(receipt["kind"] == expected, f"expected {expected}, saw {receipt['kind']}")
        if expected not in ("Ask", "Installed"):
            require(receipt["effect"] == ["Quiet"], "unexpected live effect")
        return receipt, deploy

    def inspect(kind, records=None):
        receipt, read = put("runner", ["Inspect"], "Observed")
        payload = dict(receipt=receipt, run=run, read=read, records=records, correction=correction)
        action = task_worker.inspect(**payload) if replay else isolated(task_worker, **payload)
        if saved is not None:
            require(action[:2] == ["Buffered", saved], "lost or changed buffered input")
            action = action[2]
        require(action[0] == kind, f"expected {kind} on restart")
        return action

    def ask():
        submitted, _ = put("agent", ["Step"], "Ask")
        recovered = inspect("AwaitAnswer")
        require(recovered[1:] == submitted["effect"][1:], "model offer changed on restart")
        return recovered[1:]

    def start(event):
        view = None
        if not restore or event == "create":
            _, counter, _, base, *_ = inspect("Idle")
        else:
            receipt, read = put("runner", ["Refresh"], "Refreshed")
            # Reintroduce the same stale cache even after the first successful refresh.
            payload = dict(receipt=receipt, read=read, run=run, cached=views[0] if views else None)
            view = task_worker.refresh(**payload) if replay else isolated(task_worker, **payload)
            views.append(view)
            counter, base = view["counter"], view["base"]
            if event == "include-waiting":
                for old in stale_bases(base):
                    put("agent", ["Event", counter, old, event], "Ignored")
        put("agent", ["Event", counter, base, event], "Hear")
        number, context = ask()
        if view is not None:
            require(number == counter and context[1] == [view[k] for k in (
                "revision", "base", "manifest", "fallback", "rows")], "refreshed store disagrees with Ask")
        return number, context

    def stale_bases(base):
        return [writer for writer in dict.fromkeys(v["base"] for v in views) if writer != base]

    def answer(number, body, kind):
        return put("helper", ["Answer", number, body], kind)

    def retry(decision):
        record = winners.get(decision[1])
        receipt, _ = put("owner", decision, "Recalled" if record else "Ignored")
        if record:
            require(receipt["details"] == record, "retry lost the winning decision")

    def lookup(ticket, check):
        receipt, read = put("runner", ["Decision", ticket], "Decision")
        payload = dict(receipt=receipt, run=run, read=read, comparison=[ticket, check])
        answer = task_worker.decision(**payload) if replay else isolated(task_worker, **payload)
        expected = ["Decided", winners[ticket]] if ticket in winners else ["Unknown", ticket, check]
        require(answer == expected, "decision read disagrees with the earlier comparison")
        return answer

    def read_batch():
        def fetch(signal):
            part, request = put("runner", signal, "BatchPage")
            return [request, part]

        receipt, read = put("runner", ["LastBatch"], "LastBatch")
        if receipt["details"][1][:1] == ["Available"]:
            writer = expected_batch["second"][0]
            require(receipt["details"] == [read, ["Available", writer]], "wrong available batch")
            put("runner", ["SavePage", writer, "0"], "SavePage")
            # Discard the reply. Read the same position without another write.
            read, receipt = fetch(["BatchPage", writer, "0"])
        ordinal = 0
        while receipt["details"][1][:1] == ["Indexing"]:
            writer = expected_batch["second"][0]
            payload = dict(receipt=receipt, read=read, run=run, writer=writer)
            command = batch_worker.index_request(**payload) if replay else isolated(batch_worker, **payload)
            require(command == ["IndexBatch", writer, str(ordinal)], "wrong index position")
            put("runner", command, "IndexBatch")
            # Drop the write reply. A replacement uses only the fresh observation.
            receipt, read = put("runner", ["LastBatch"], "LastBatch")
            ordinal += 1
        match receipt["details"][1]:
            case ["Page" | "Slice", writer, *_]:
                view = collect_pages([[read, receipt]], run, writer, fetch, replay=replay)
            case _:
                payload = dict(receipt=receipt, read=read, run=run)
                view = batch_worker.recover(**payload) if replay else isolated(batch_worker, **payload)
        # Only the coordinator retains the original question, answer and results.
        require(view and view == expected_batch, "batch read disagrees with the original calls")
        return view["action"]

    def finish_batch(base, ticket, tested, mode, expected):
        nonlocal earlier_call, earlier_result
        # A replacement knows neither the Check receipt nor the first worker's plan.
        def resume():
            return read_batch() if recover_batch else inspect("Continue")

        call = resume()
        require(call == ["Continue", base, ticket, tested] == resume(), "lost batch position")
        put("owner", ["Decide", ticket, tested, mode], "Ignored")
        put("agent", ["Step"], "Ignored")
        if recover_batch and earlier_call:
            put("helper", earlier_result, "Ignored")
            put("runner", earlier_call, "Ignored")
        else:
            put("helper", call, "Ignored")
            put("runner", [*call[:3], ticket], "Ignored")
        note, writer = put("runner", call, "Note")
        require(note["details"] == [base, expected, []], "batch used the proposed tool")
        if recover_batch:
            earlier_call = call
            earlier_result = ["Result", expected_batch["offer"][1], "open_tasks", expected]
            expected_batch.update(second=[writer, expected], action=None)
            read_batch()
        else:
            put("runner", call, "Ignored")

    def lesson(create, mode, *, resumed=None):
        nonlocal rival, original
        if resumed is None:
            n, context = start("create" if create else "include-waiting")
        else:
            n, context = ask()
            require(context[3] == resumed and context[1][4] == [["A", "open"], ["B", "done"], ["C", "waiting"]],
                    "correction did not start one lesson")
        _, (_, base, current, _, rows), job, _ = context
        require(bool(current) != create and job == ["Lesson", []], "wrong model context")
        if create:
            answer(n, ["Wants", "open_tasks"], "Ignored")
        competing = race and not create and mode is not None
        batched = batch and not create and mode is not None
        drafts = ["initial"] if create else ["regression", "repair"]
        if competing:
            drafts.append("alternative")
        for attempt in drafts:
            if attempt == "alternative":
                original = context[2]
                rival = ["Decide", *original[1:3], mode]
                put("owner", rival, "Ignored")
            payload = dict(offer=["AskModel", n, context], batch=batched)
            proposal = task_model.propose(**payload) if replay else isolated(task_model, **payload)
            draft = proposal[2][1][3] if batched else proposal[2][3]
            draft[3] = mm2.compile_program(draft[3])
            if mode is None:
                for old in stale_bases(base):
                    answer(n, ["Define", old, context[2][1], draft], "Ignored")
            if recover_batch and batched and attempt == "repair":
                read_batch()
            elif attempt in ("repair", "alternative"):
                answer(n, ["Define", base, [], draft], "Ignored")
            prior = context[3]
            _, ticket = put("helper", proposal, "Proposed")
            put("helper", proposal, "Ignored")
            if recover_batch and batched:
                testing = ["Testing", ticket, context[2][1], draft]
                expected_batch.update(offer=payload["offer"], answer=proposal, first=testing,
                                      second=[], action=["Check", ticket])
                check = read_batch()
            else:
                check = inspect("Check")
            require(check == ["Check", ticket], "worker lost the pending draft")
            put("agent", check, "Ignored")
            bad = attempt == "regression"
            result, tested = put("runner", check, "Revise" if bad else "Compared")
            put("runner", check, "Ignored")
            expected = ["Add", ["Did", "propose", result["details"]], prior]
            if batched:
                value = ["Ids", ["A"]]
                if recover_batch:
                    expected_batch.update(first=result["details"], action=["Continue", base, ticket, tested])
                finish_batch(base, ticket, tested, mode, value)
                expected = ["Add", ["Did", "open_tasks", value], expected]
            require(inspect("Step") == ["Step"], "missing continuation")
            previous = n
            n, context = ask()
            require(n == ["Next", previous] and context[1][2] == current and context[1][4] == rows
                    and context[3] == expected, "wrong history or counter after check")
            if bad:
                require(result["details"][-1] == ["Witness", "done", "No", "Yes"], "lost counterexample")
            if attempt == "alternative":
                alternative = result["details"]
                require(alternative[3] == original[1] and alternative[4][3] == original[4][3][::-1]
                        and alternative[5] == original[5] and context[2] == ["Pair", base, original, alternative],
                        "lost an independent comparison")
        if mode is None:
            # Leave the new comparison to the owner. Neither prior decision fits.
            answer(n, ["Rests"], "Pause")
            for stale in decisions:
                retry(stale)
            if rival:
                retry(rival)
                put("owner", ["Decide", ticket, rival[2], choice], "Ignored")
                put("owner", ["Decide", rival[1], tested, choice], "Ignored")
                require(result["details"][4] == original[4], "wrong draft on the next comparison")
            put("runner", ["Refresh"], "Ignored")
            waiting = inspect("AwaitOwner")
            require(waiting == ["AwaitOwner", ticket, tested], "lost the next comparison")
            return waiting
        decision = ["Decide", ticket, tested, mode]
        if recover_batch and batched:
            read_batch()
        else:
            put("owner", decision, "Ignored")
        answer(n, ["Rests"], "Pause")
        if competing:
            require(inspect("Alternatives") == ["Alternatives", rival[1:3], [ticket, tested]], "lost comparison")
            put("owner", ["Decide", ticket, rival[2], mode], "Ignored")
            put("owner", ["Decide", rival[1], tested, mode], "Ignored")
        else:
            require(inspect("AwaitOwner") == ["AwaitOwner", ticket, tested], "lost comparison")
        put("runner", decision, "Ignored")
        kind = "Kept" if mode == "Keep" else "Adopted"
        _, writer = put("owner", decision, kind)
        if recover_decisions:
            before = context[1][:2]
            after = before if mode == "Keep" else [before[0] + 1, writer]
            winners[ticket] = [decision, writer, kind, before, after]
        retry(decision)
        if competing:
            if mode == "Keep":
                require(inspect("AwaitOwner") == ["AwaitOwner", *rival[1:3]], "Keep displaced the other draft")
                _, kept = put("owner", rival, "Kept")
                winners[rival[1]] = [rival, kept, "Kept", before, before]
            retry(rival)
        decisions.append(decision)
        return writer

    def query(expected, shadow=None, *, send=False, resumed=None):
        if resumed is None:
            n, context = start("query-send" if send else "query")
        else:
            n, context = ask()
            require(context[3] == resumed, "wrong history on resumption")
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

    def interrupt(offer, log, *, event=None):
        nonlocal saved
        # Each read goes to a new worker. The first stops before submitting.
        stale = inspect("Start")
        start = inspect("Start")
        require(start == stale == ["Start", offer], "different replacement offer")
        put("runner", start, "Ignored")
        put("owner", ["Rollback", offer[5]], "Ignored")
        _, winner = put("helper", start, "Started")
        if log is not None and not replay:
            # Synthetic input from the expected offer and winning submission.
            # Never reconstruct this separate file from Inspect or on replay.
            helpers.append(log, ["Accepted", run, offer, winner])
        # Withhold both the winning receipt and any destination evidence.
        put("helper", stale, "Ignored")
        require(inspect("AwaitOutcome") == ["AwaitOutcome", offer, winner], "Start lost")
        put("owner", ["Unknown", offer, offer[6]], "Ignored")
        _, hold = put("owner", ["Unknown", offer, winner], "Held")
        put("owner", ["Rollback", offer[5]], "Ignored")
        put("helper", start, "Ignored")
        put("helper", ["Finish", offer, winner, "SUCCESS"], "Ignored")
        put("agent", ["Step"], "Ignored")
        waiting = ["AwaitOutcome", offer, winner, hold]
        require(inspect("AwaitOutcome") == waiting, "hold lost")
        if log is None:
            require(inspect("AwaitOutcome") == waiting, "hold lost")
            return waiting, None
        if event:
            incoming = ["Buffer", hold, event]
            _, intake = put("agent", incoming, "Buffered")
            saved = [hold, intake, incoming[2]]
            require(inspect("AwaitOutcome") == waiting, "intake changed the held offer")
            put("agent", incoming, "Ignored")
            put("agent", ["Buffer", hold, "query.2"], "Ignored")
            put("agent", ["Resume", saved], "Ignored")
            put("helper", start, "Ignored")
            put("agent", ["Step"], "Ignored")
            require(inspect("AwaitOutcome") == waiting, "duplicate changed the hold")
        try:
            records = helpers.read(log)
        except (OSError, ValueError) as exc:
            raise ValueError("missing or invalid synthetic destination record") from exc
        _, proposal = inspect("ForOwner", records)
        accepted = ["Accepted", run, offer, winner]
        require(proposal == ["Confirm", hold, [accepted]], "wrong owner proposal")
        put("helper", proposal, "Ignored")
        put("owner", ["Confirm", winner, records], "Ignored")
        _, writer = put("owner", proposal, "Recorded")
        # Lose the receipt. A delayed duplicate cannot add a second Did.
        put("owner", proposal, "Ignored")
        put("helper", start, "Ignored")
        put("owner", ["Rollback", offer[5]], "Ignored")
        statement = ["OwnerConfirmed", accepted, hold, writer]
        for _ in range(2):
            require(inspect("Recorded") == ["Recorded", statement], "missing owner statement")
        n, context = ask()
        require(context[2] == [] and context[3][1] == ["Did", "send.0", statement]
                and context[3][2][1] == ["Did", "open_tasks", offer[-1]], "wrong continuation")
        if event:
            put("agent", ["Resume", saved], "Ignored")
        answer(n, ["Rests"], "Pause")
        history = None
        if event:
            resume = inspect("Resume")
            require(resume == ["Resume", saved], "wrong input after Pause")
            put("owner", ["Rollback", offer[5]], "Ignored")
            put("agent", ["Resume", [hold, winner, incoming[2]]], "Ignored")
            require(inspect("Resume") == resume, "replacement lost the saved input")
            put("agent", resume, "Hear")
            saved = None
            require(inspect("Step") == ["Step"], "lost Hear on restart")
            put("agent", resume, "Ignored")
            put("agent", incoming, "Ignored")
            history = ["Add", ["User", incoming[2]], ["Add", ["Rested"], context[3]]]
        return statement, history

    put("owner", None, "Installed")
    first = lesson(True, "Extend")
    first_offer = query(["A"], send=correction)
    history = None
    if correction:
        first_statement, history = interrupt(first_offer, destination.with_name("first-destination.jsonl"),
                                             event="include-waiting")
    second = lesson(False, choice, resumed=history)
    offer = query(["A", "C"] if choice == "Replace" else ["A"],
                  ["A", "C"] if choice == "Augment" else None, send=hold_send)
    if hold_send:
        outcome, history = interrupt(offer, destination, event="query.1" if buffering else None)
        if destination is None:
            return dict(choice=choice, decisions=decisions, queries=queries, final=outcome)
        if history is not None:
            query(offer[-1][1], ["A", "C"] if choice == "Augment" else None, resumed=history)
    if choice != "Keep":
        put("agent", ["AddD", second], "Added")
        put("owner", ["Rollback", first], "Ignored")
        put("owner", ["Rollback", second], "Restored")
        if recover_batch:
            read_batch()
        else:
            put("owner", ["Rollback", second], "Ignored")
        for stale in decisions:
            retry(stale)
        if rival:
            retry(rival)
        query(["A", "D"])
    result = dict(choice=choice, decisions=decisions, queries=queries, final=inspect("Idle"))
    if destination is not None:
        result["statement"] = outcome
    if correction:
        result["first_statement"] = first_statement
    if restore:
        result["final"] = lesson(False, None)
        result["refreshes"] = [[v[k] for k in ("revision", "base", "origin", "same_manifest")] for v in views]
    if recover_decisions:
        # A fresh reader gets the comparison IDs, never the owner's choice or receipt.
        result["outcomes"] = [lookup(*decision[1:3]) for decision in decisions]
        _, ticket, check = result["final"]
        old = decisions[-1]
        other = "Keep" if choice != "Keep" else "Replace"
        put("owner", [*old[:3], other], "Ignored")
        put("owner", ["Decide", ticket, old[2], choice], "Ignored")
        put("owner", ["Decide", old[1], check, choice], "Ignored")
        result["outcomes"].append(lookup(ticket, check))
        if rival:
            result["rival"] = lookup(*rival[1:3])
        require(inspect("AwaitOwner") == result["final"], "old decision displaced new comparison")
    if recover_batch:
        read_batch()
        result["last_batch"] = [*expected_batch["first"][1:3], *expected_batch["second"]]
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--choice", choices=("Keep", "Augment", "Replace"))
    action.add_argument("--verify", action="store_true")
    delivery = parser.add_mutually_exclusive_group()
    delivery.add_argument("--hold-send", dest="protocol", action="store_const", const="task-send",
                          help="stop the second query with a synthetic Start and no outcome")
    delivery.add_argument("--confirm-send", dest="protocol", action="store_const", const="task-confirm",
                          help="supply one synthetic destination record and simulate owner confirmation")
    delivery.add_argument("--buffer-input", dest="protocol", action="store_const", const="task-buffer",
                          help="save a new question while held and resume it after confirmation and Pause")
    delivery.add_argument("--buffer-correction", dest="protocol", action="store_const", const="task-correction",
                          help="save the waiting-task correction during the first of two held replies")
    delivery.add_argument("--restore-worker", dest="protocol", action="store_const", const="task-restore",
                          help="restore the first worker's cache and compare a new proposal after both replies")
    delivery.add_argument("--recover-decisions", dest="protocol", action="store_const", const="task-decision",
                          help="recover the owner choices while a new comparison awaits a decision")
    delivery.add_argument("--race-drafts", dest="protocol", action="store_const", const="task-race",
                          help="compare two task drafts against the same base and submit the second choice first")
    delivery.add_argument("--batch-edit", dest="protocol", action="store_const", const="task-batch",
                          help="use the offered tool after proposing a change in the same model answer")
    delivery.add_argument("--last-batch", dest="protocol", action="store_const", const="last-batch",
                          help="recover the two-call question and results from one read through rollback")
    delivery.add_argument("--saved-batch", dest="protocol", action="store_const", const="saved-batch",
                          help="keep the completed pair with its original question instead of walking Past")
    delivery.add_argument("--archived-batch", dest="protocol", action="store_const", const="archived-batch",
                          help="peek at the pending job and the last completed question on two channels together")
    delivery.add_argument("--paged-batch", dest="protocol", action="store_const", const="paged-batch",
                          help="recover completed questions in pages bound to the Note writer")
    delivery.add_argument("--deferred-batch", dest="protocol", action="store_const", const="deferred-batch",
                          help="build the completed question index in separate runner commands after Note")
    delivery.add_argument("--direct-batch", dest="protocol", action="store_const", const="direct-batch",
                          help="read completed question pages directly from Past without an index")
    delivery.add_argument("--window-batch", dest="protocol", action="store_const", const="window-batch",
                          help="save the last question page and unread tail separately from the live cell")
    args = parser.parse_args()
    protocol = args.protocol or "tasks"
    if args.verify:
        require(helpers.read(args.directory / "trace.jsonl")[0]["protocol"] == protocol, "wrong protocol")
        result = gslt_probe.verify(args.directory)
    else:
        result = gslt_probe.drive(args.directory, args.choice, protocol=protocol)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
