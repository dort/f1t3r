"""Unsigned PendingCall comparison. The host supplies settled replies in request order."""
from pathlib import Path
from tempfile import TemporaryDirectory

from . import direct_batch, evidence, flat_cost, flat_worker, gslt_probe, helpers
from . import mm2, pending_call, pending_worker, task_model, task_probe
from .batch_cost import size
from .deploy import digest
from .flat_batch import encode
from .probe import require
from .protocol import check_receipt, run_id


def fixture(run, keys):
    """Rebuild the same historical confirmations without keeping the seed directory."""
    original = digest("paged-batch:" + run_id(run))[:32]
    header = dict(protocol="paged-batch", mode="reference", run=original, keys=evidence.KEYS, choice="Replace")
    with TemporaryDirectory() as tmp:
        directory = Path(tmp)
        helpers.append(directory / "trace.jsonl", header)
        gslt_probe.execute(directory, header)
        # Replay the synthetic rollback once. Only the projection is installed.
        state, command, _ = flat_cost.branch(directory, 100, run)
    require(run != original, "seed and installation must have distinct run IDs")
    source = flat_cost.installation(state, run, keys)
    return pending_call.add_reader(source, run), state, command


def exercise(run, seed, previous, batch):
    """Use the linked controller to check the full wire receipt at every cut."""
    state = seed

    def accept(role, signal, result, expected):
        nonlocal state
        reply, deploy = result
        kind, after, effect, details = direct_batch.transition(state, role, signal, deploy, run=run)
        require(kind == expected and (kind == "Ask" or effect == ["Quiet"]), "unexpected reference transition")
        want = dict(run=run, kind=kind, effect=effect, details=details)
        if not direct_batch.lookup(signal):
            want["state"] = after[:3]
        check_receipt(reply, encode(want))
        state = after
        return reply, deploy

    def issue(role, signal, expected):
        result, = batch([(role, encode(signal))])
        return accept(role, signal, result, expected)

    def peek(expected):
        (reply, read), = batch([("runner", ["PendingCall"])])
        check_receipt(reply, dict(run=run, kind="PendingCall", effect=["Quiet"], details=[read, expected]))
        return reply, read

    # Complete question 209. Its first page retains the seeded test writer
    # "check" even though the completion and both reads have fresh IDs.
    _, writer = issue("runner", previous, "Note")
    issue("runner", ["LastBatch"], "LastBatch")
    issue("runner", ["BatchPage", writer, "19"], "BatchPage")
    ask, _ = issue("agent", ["Step"], "Ask")
    offer = ask["effect"]
    require(offer[1] == 210 and len(offer[2][3]) == 320, "wrong repair question")
    answer = task_probe.isolated(task_model, offer=offer, batch=True, flat=True)
    tool = answer[2][1][3]
    tool[3] = mm2.compile_program(tool[3])
    linked = ["Answer", state[0][4][1], answer[2]]
    check_receipt(dict(signal=answer), dict(signal=encode(linked)))
    _, ticket = issue("helper", linked, "Proposed")
    _, tested = issue("runner", ["Check", ticket], "Compared")

    # Each replacement receives only its own verified read and envelope IDs.
    command = ["Continue", seed[1][1], ticket, tested]
    compact, read = peek([210, command])
    first = task_probe.isolated(pending_worker, receipt=compact, run=run, read=read)
    full, read = issue("runner", ["LastBatch"], "LastBatch")
    second = task_probe.isolated(flat_worker, receipt=full, run=run, read=read)
    require(first == second == command, "runners disagree about the remaining call")
    issue("runner", previous, "Ignored")

    # Never order the contenders by arrival or assume a missing result lost.
    pair = batch([("runner", first), ("runner", second)])
    require(sorted(reply["kind"] for reply, _ in pair) == ["Ignored", "Note"], "expected one local Note")
    winner = next(i for i, (reply, _) in enumerate(pair) if reply["kind"] == "Note")
    note, completed = accept("runner", command, pair[winner], "Note")
    accept("runner", command, pair[1 - winner], "Ignored")
    value = ["Ids", ["A", "D"]]
    require(note["details"] == [command[1], value, []], "wrong answer from the offered definition")
    peek([])
    history, _ = issue("runner", ["LastBatch"], "LastBatch")
    page = history["details"][1]
    require(page[:3] == ["Slice", completed, "0"] and page[4][3] == [completed, value],
            "history lost the winning writer")
    after, _ = issue("agent", ["Step"], "Ask")
    following = after["effect"]
    require(following[1] == 211 and following[2][3] == [
        ["Did", "open_tasks", value], ["Did", "propose", page[4][2]], *offer[2][3]],
        "next question lost or duplicated a result")
    issue("helper", ["Answer", state[0][4][1], ["Rests"]], "Pause")
    for prior in seed[3]:
        issue("runner", ["Decision", prior], "Decision")
    decision, _ = issue("runner", ["Decision", ticket], "Decision")
    require(decision["details"][2] == [] and state[2] == page[4][2] and state[1] == seed[1],
            "repair did not remain open")
    return dict(question=offer[1], next_question=following[1], proposal=ticket, check=tested,
                queue=winner + 1, writer=completed, answer=value, pending="AwaitOwner",
                compact_bytes=size(compact), full_bytes=size(full))
