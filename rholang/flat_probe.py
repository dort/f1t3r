"""Finish the seeded two-call repair offline. Dispatch, signing and transport are absent."""
import argparse
import json
from pathlib import Path

from . import evidence, flat_adapter, flat_cost, flat_worker, helpers, index_cost, mm2
from . import page_cost, pending_call, pending_worker, task_model, task_probe
from .batch_cost import size
from .batch_worker import PAGE_WIDTH
from .deploy import digest
from .flat_batch import encode
from .gslt_probe import replay_page_source
from .probe import require
from .protocol import check_receipt

URI = "rho:id:" + "a" * 54


def compare(directory, turns=100, *, saved=None, run="0" * 32, compact=False):
    # The fixture is a new installation. Earlier confirmations must retain
    # their source run even when the current envelope has another ID.
    seed, _, command, _ = index_cost.fixture(directory, turns)
    source, start, expected_note = flat_cost.note_fixture(directory, turns, run, evidence.KEYS)
    if compact:
        source = pending_call.add_reader(source, run)
    require(start == command, "wrong initial continuation")
    direct = seed[:5]
    flat = encode(direct)
    rows = []
    if saved is not None:
        saved = iter(saved)

    def observe(actor, signal, deploy, receipt):
        term = flat_adapter.term(signal, run, URI)
        row = dict(actor=actor, signal=signal, deploy=deploy, term_sha256=digest(term),
                   status="simulated", receipt=receipt)
        observed = next(saved, None) if saved is not None else None
        if not rows:
            installation = source
            if not compact and isinstance(observed, dict):
                installation = replay_page_source(source, observed.get("installation_sha256"), had_to_string=False)
            row["installation_sha256"] = digest(installation)
        if saved is not None:
            check_receipt(observed, row)
        rows.append(row)
        return receipt

    def put(actor, signal, deploy, expected, *, command=None):
        nonlocal direct, flat
        direct, flat, receipt = flat_adapter.paired(direct, flat, actor, signal, deploy, run, command=command)
        require(receipt["kind"] == expected and (expected == "Ask" or receipt["effect"] == ["Quiet"]),
                f"unexpected result at {deploy}")
        return observe(actor, command if command is not None else encode(signal), deploy, receipt)

    def peek(deploy, expected):
        signal = ["PendingCall"]
        kind, same, effect, details = pending_call.transition(flat, "runner", signal, deploy, run=run)
        require(same == flat, "peek changed the task")
        receipt = dict(run=run, kind=kind, effect=effect, details=details)
        check_receipt(receipt, dict(run=run, kind="PendingCall", effect=["Quiet"], details=[deploy, expected]))
        return observe("runner", signal, deploy, receipt)

    check_receipt(put("runner", command, "note", "Note"), expected_note)
    # Compute the linked oracle separately. Neither process below gets this state.
    reference, resume, repair = page_cost.prepare([*direct, []], run, repair=True)
    put("runner", ["LastBatch"], "first", "LastBatch")
    earlier = len(flat[0][3][1]) - 2  # Exclude the two results of the rejected draft.
    last = (earlier - 1) // PAGE_WIDTH
    put("runner", ["BatchPage", "note", str(last)], "last", "BatchPage")
    offer = put("agent", ["Step"], "step", "Ask")["effect"]
    check_receipt(dict(offer=offer), dict(offer=encode(repair["offer"])))
    answer = task_probe.isolated(task_model, offer=offer, batch=True, flat=True)
    tool = answer[2][1][3]
    tool[3] = mm2.compile_program(tool[3])

    # An old worker can send the right program and the old wire format.
    # Submit its actual unary signal to the flat branch without converting it.
    stale = repair["answer"]
    refused = flat_adapter.transition(flat, "helper", stale, "unary", run=run)
    require(refused == ("Ignored", flat, ["Quiet"], []), "accepted a unary answer")
    observe("helper", stale, "unary", dict(run=run, kind="Ignored", state=flat[:3], effect=["Quiet"], details=[]))

    put("helper", repair["answer"], "repair", "Proposed", command=answer)
    put("runner", ["Check", "repair"], "retest", "Compared")
    require(direct == reference[:5], "different comparison")
    # Drop the Check reply. Only this new runner observation crosses the process boundary.
    if compact:
        read = peek("resume", [offer[1], resume])
        call = task_probe.isolated(pending_worker, receipt=read, run=run, read="resume")
    else:
        read = put("runner", ["LastBatch"], "resume", "LastBatch")
        call = task_probe.isolated(flat_worker, receipt=read, run=run, read="resume")
    require(call == resume, "different remaining call")
    put("runner", command, "old-call", "Ignored")
    put("owner", ["Decide", *call[2:], "Replace"], "early", "Ignored")
    note = put("runner", call, "next", "Note")
    require(note["details"] == ["local-150", ["Ids", ["A", "D"]], []], "used the proposed version")
    put("runner", call, "duplicate", "Ignored")
    if compact:
        peek("no-call", [])  # Only the independent historical read below can identify the winner.
    page = put("runner", ["LastBatch"], "complete", "LastBatch")["details"][1]
    require(page[:3] == ["Slice", "next", "0"] and
            page[4] == [offer[1], offer[2][1], encode(repair["first"]), ["next", note["details"][1]]],
            "wrong completing writer or question")

    follow = put("agent", ["Step"], "after", "Ask")["effect"]
    require(follow[2][3] == [["Did", "open_tasks", note["details"][1]],
                            ["Did", "propose", page[4][2]], *offer[2][3]], "lost or reordered results")
    put("helper", ["Answer", direct[0][4][1], ["Rests"]], "pause", "Pause")
    for ticket, record in seed[3].items():
        recalled = put("owner", record[0], "recall-" + ticket, "Recalled")
        require(recalled["details"] == record, "different historical choice")
    decision = put("runner", ["Decision", call[2]], "decision", "Decision")
    require(decision["details"] == ["decision", call[2], []] and flat[1] == seed[1]
            and flat[2] == page[4][2] and flat[3] == seed[3], "repair did not wait for the owner")
    if saved is not None:
        end = object()
        require(next(saved, end) is end, "extra observation")
    report = dict(turns=turns, question=offer[1], entries=len(offer[2][3]), action=call,
                  read_bytes=size(read), second=page[4][3], next_question=follow[1],
                  max_depth=max(flat_cost.depth(r["receipt"]) for r in rows),
                  observations=len(rows), decisions=len(flat[3]), pending=["AwaitOwner", *call[2:]])
    return report, rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="verified paged-batch Replace run")
    parser.add_argument("--turns", type=int, choices=(0, 1, 10, 100), default=100)
    parser.add_argument("--pending-call", action="store_true", help="recover Continue without returning Past")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--save", type=Path, help="write a new synthetic trace")
    mode.add_argument("--verify", type=Path, help="replay a saved synthetic trace against both controllers")
    args = parser.parse_args()
    saved = helpers.read(args.verify) if args.verify else None
    result, rows = compare(args.directory, args.turns, saved=saved, compact=args.pending_call)
    if args.save:
        with args.save.open("x") as output:
            for row in rows:
                print(json.dumps(row), file=output)
    print(json.dumps(result, indent=2))
