"""Interrupt recovery at a page boundary and measure the two completed task batches."""
import argparse
import json
from pathlib import Path

from . import archived_batch, batch_worker, gslt, gslt_probe, helpers, mm2, paged_batch, task_model, task_probe
from .batch_cost import entries, query, size
from .probe import require


def start(directory):
    header, *rows = helpers.read(directory / "trace.jsonl")
    require(header["protocol"] == "paged-batch" and header["choice"] == "Replace", "need paged-batch Replace")
    gslt_probe.execute(directory, header, saved=iter(rows))
    run = header["run"]
    roles = {key: role for role, key in header["keys"].items()}
    state = paged_batch.initial()
    for row in rows[1:150]:
        _, state, _, _ = paged_batch.transition(state, roles[row["signer"]], row["signal"], row["deploy"], run=run)
    require(state[1][:2] == [3, "local-150"] and state[4] == ["local-104"], "missing rollback")
    return state, run


def long_history(directory, turns=100):
    state, run = start(directory)
    archive = state[5]
    for n in range(turns):
        for i, (actor, signal, kind) in enumerate(query(state[0][2][1])):
            state, _, _ = step(state, run, actor, signal, f"query-{n}-{i}", kind)
            require(state[5] == archive, "ordinary query rewrote the archive")
    return state, run


def step(state, run, actor, signal, deploy, expected):
    kind, after, effect, details = paged_batch.transition(state, actor, signal, deploy, run=run)
    require(kind == expected and (expected == "Ask" or effect == ["Quiet"]), f"unexpected {kind}")
    return after, effect, details


def prepare(state, run, repair=False):
    """Stop just before Continue. The two questions use the same tool and have different histories."""
    if not repair:
        event = ["Event", state[0][2][1], "local-150", "include-waiting"]
        state, _, _ = step(state, run, "agent", event, "event", "Hear")
    draft, check = ("repair", "retest") if repair else ("draft", "check")
    state, offer, _ = step(state, run, "agent", ["Step"], "ask-" + draft, "Ask")
    answer = task_model.propose(offer, batch=True)
    tool = answer[2][1][3]
    tool[3] = mm2.compile_program(tool[3])
    state, _, _ = step(state, run, "helper", answer, draft, "Proposed")
    state, _, first = step(state, run, "runner", ["Check", draft], check, "Compared" if repair else "Revise")
    view = dict(offer=offer, answer=answer, first=first, action=None)
    return state, ["Continue", "local-150", draft, check], view


def read(state, run, signal, deploy):
    kind, same, effect, details = paged_batch.transition(state, "runner", signal, deploy, run=run)
    require(kind == signal[0] and state == same and effect == ["Quiet"], "read changed state")
    return [deploy, dict(kind=kind, run=run, effect=effect, details=details)]


def measure(state, run, signal, writer, expected):
    # Both publish paths overwrite the old archive on this Note.
    plain = archived_batch.transition(state, "runner", signal, writer, run=run)
    after, _, details = step(state, run, "runner", signal, writer, "Note")
    require(plain[0] == "Note" and plain[1][:5] == after[:5] and plain[3] == details, "different completion")
    kind, _, effect, body = archived_batch.transition(plain[1], "runner", ["LastBatch"], "read-00", run=run)
    single = dict(run=run, kind=kind, effect=effect, details=body)
    expected = dict(expected, second=[writer, ["Ids", ["A", "D"]]])
    require(batch_worker.recover(single, run, "read-00") == expected, "wrong archive read")

    # Stop after page zero. Each new worker has only the verified receipts.
    pages, requests = [], []
    uri = "rho:id:" + "a" * 54

    def fetch(request):
        requests.append(len(gslt.Call(request).term(run, uri).encode()))
        return read(after, run, request, f"{writer}-{len(pages):02}")

    pages.append(fetch(["LastBatch"]))
    view = task_probe.collect_pages(pages, run, writer, fetch)
    require(view == expected, "reassembled a different batch")
    costs = [size(receipt) for _, receipt in pages]
    return after, pages, dict(entries=entries(expected["offer"][2][3]), pages=len(pages),
                              cell_write=size(after[:5]), archive_write=size(plain[1][5]),
                              index_write=size(after[5]), archive_read=size(single),
                              largest_page=max(costs), total_reads=sum(costs),
                              archive_request=requests[0], page_requests=sum(requests))


def compare(directory):
    state, run = long_history(directory)
    decisions = state[3]
    state, signal, expected = prepare(state, run)
    state, pages, old = measure(state, run, signal, "note", expected)
    pending, signal, expected = prepare(state, run, repair=True)
    request = task_probe.isolated(batch_worker, pages=pages[:1], run=run, writer="note")["next_page"]
    before = read(pending, run, request, "reread")[1]["details"][1]
    require(before == pages[1][1]["details"][1], "outstanding repair displaced the old page")
    after, _, new = measure(pending, run, signal, "next", expected)
    displaced = read(after, run, request, "late")[1]["details"][1]
    require(displaced == ["Displaced", "note", "1", "next"] and after[3] == decisions, "mixed batches")
    return dict(first=old, repair=new, delayed=displaced)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    print(json.dumps(compare(parser.parse_args().directory), indent=2))
