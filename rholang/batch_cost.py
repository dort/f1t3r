"""Count LastBatch history walks and serialized cell contents. Offline, no phlo estimates."""
import argparse
import json
from pathlib import Path

from . import batch_worker, gslt_probe, helpers, last_batch, mm2, task_model, task_probe
from .probe import require


def size(value):
    return len(json.dumps(value, separators=(",", ":")).encode())


def entries(history):
    count = 0
    while history != ["Nil"]:
        _, _, history = history
        count += 1
    return count


def query(number):
    # Five writes per ordinary query, including two different Ask steps.
    return (
        ("agent", ["Event", number, "local-150", "query"], "Hear"),
        ("agent", ["Step"], "Ask"),
        ("helper", ["Answer", number, ["Wants", "open_tasks"]], "Note"),
        ("agent", ["Step"], "Ask"),
        ("helper", ["Answer", ["Next", number], ["Rests"]], "Pause"),
    )


def compare(directory):
    """Run both storage choices in lockstep from the same verified Replace commands."""
    header, *rows = helpers.read(directory / "trace.jsonl")
    require(header["protocol"] == "saved-batch" and header["choice"] == "Replace", "need saved-batch Replace")
    gslt_probe.execute(directory, header, saved=iter(rows))
    run = header["run"]
    roles = {key: role for role, key in header["keys"].items()}
    cells = [last_batch.initial(), last_batch.initial()]

    def put(actor, signal, deploy, expected):
        results = []
        for i, cell in enumerate(cells):
            kind, cells[i], effect, details = last_batch.transition(
                cell, actor, signal, deploy, run=run, retain=bool(i))
            require(kind == expected, f"expected {expected}, got {kind}")
            results.append((effect, details))
        require(cells[0][:4] == cells[1][:4] and results[0] == results[1], "storage changed behaviour")
        return results[0]

    def observe(read, offer, writer, ids):
        _, details = put("runner", ["LastBatch"], read, "LastBatch")
        receipt = dict(kind="LastBatch", run=run, effect=["Quiet"], details=details)
        view = task_probe.isolated(batch_worker, receipt=receipt, run=run, read=read)
        require(view["offer"] == offer and view["second"] == [writer, ["Ids", ids]]
                and view["action"] is None, "wrong completion")
        index, saved = cells
        history = index[0][3][1]
        found, calls = last_batch.find_batch(history, index[4])
        require(found == saved[4] == details[1], "wrong pair")
        return dict(live_entries=entries(history), find_calls=calls, copied_entries=entries(saved[4][3]),
                    index_bytes=size(index[4]), saved_bytes=size(saved[4]))

    for row in rows[1:150]:
        put(roles[row["signer"]], row["signal"], row["deploy"], row["receipt"]["kind"])
    require(cells[0][1][:2] == [3, "local-150"], "missing rollback")
    original = rows[88]["receipt"]["effect"]
    previous = extra = 0
    for turns in (0, 1, 10, 100):
        for n in range(previous, turns):
            for i, (actor, signal, kind) in enumerate(query(cells[0][0][2][1])):
                put(actor, signal, f"query-{n}-{i}", kind)
                extra += size(cells[1]) - size(cells[0])
        previous = turns
        before = observe(f"read-{turns}", original, "local-104", ["A"])

        # Branch at rest, then return to the query sequence. Each independent
        # branch uses the same writer lengths to isolate the change in history.
        branch = cells.copy()
        put("agent", ["Event", cells[0][0][2][1], "local-150", "include-waiting"], "event", "Hear")
        offer, _ = put("agent", ["Step"], "ask", "Ask")
        answer = task_model.propose(offer, batch=True)
        draft = answer[2][1][3]
        draft[3] = mm2.compile_program(draft[3])
        put("helper", answer, "draft", "Proposed")
        put("runner", ["Check", "draft"], "check", "Revise")
        put("runner", ["Continue", "local-150", "draft", "check"], "note", "Note")
        after = observe("new-read", offer, "note", ["A", "D"])
        cells[:] = branch
        yield dict(turns=turns, extra_query_bytes=extra, before=before, after=after)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    print(json.dumps(list(compare(parser.parse_args().directory)), indent=2))
